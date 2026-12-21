"""Long run (journal experiment X35): does the link stay correct and fast for 24 hours?

    python experiments/soak.py --hours 0.05                                     # 3-minute smoke test, simulation
    python experiments/soak.py --hours 24 --external-sender <BOARD IP>          # the board as camera, 24 h
    python experiments/soak.py --hours 24 --external-sender <BOARD IP> --attacker <PI 5 IP> --attack-every 30
    python experiments/soak.py --summarise sim_out/runs/board_soak              # table only (also after a crash)

Short runs cannot show slow faults: a counter or nonce that wraps, a memory leak in a node, a clock that drifts,
a board that heats up and slows, a key ratchet that fails after many epochs. This starts the receiver (and the
channel and, without --external-sender, the simulated sender) like experiments/scenario.py, then for --hours:
rekeys every --rekey-min minutes (operator command to the sender), optionally runs one attack every
--attack-every minutes (rotating bitflip, splice, replay, downgrade), and writes ONE ROW PER MINUTE to
minutes.csv as it goes (flushed, so a crash or power cut keeps everything up to the last minute; the bus
log is drained every few seconds, so memory stays flat for any length):
    frames ok / lost / rejected (tag-mismatch, replay, malformed, late, stale-epoch) at the receiver,
    latency median and p95 of accepted frames, sender fps and mode, max threat, false-alarm windows (threat
    >= 0.5 outside attacks), rekeys seen, key epoch, chip temperature (temp_c from the sender: Zynq XADC on
    the board, thermal zone on a laptop or Pi 5), resident memory of the local nodes (Linux only).
The summary (summary.json, summary.md) gives totals, the worst minute and the fps and temperature drift
(first hour against last hour). Re-sync the board clock first (software/scripts/set_board_clock.py), or the
latency is wrong; for 24 h run chrony on the Pi 5 as the time server (software/system/pi5/README.md).
"""
import argparse
import csv
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
import scenario as sc_mod                    # noqa: E402  (sets sys.path and PYTHONPATH for the nodes)
from link import config, wire                # noqa: E402
from link.buslog import BusLogger            # noqa: E402

ATTACKS = ["bitflip", "splice", "replay", "downgrade"]
COLS = ["minute", "t_end", "ok", "lost", "rejected", "tag_mismatch", "replay", "malformed", "late", "stale_epoch",
        "latency_ms_median", "latency_ms_p95", "fps_mean", "modes", "threat_max", "false_alarm_windows",
        "windows", "rekeys", "epoch", "temp_c", "rss_mb", "attack"]


def rss_mb(pids):
    tot = 0
    for p in pids:
        try:
            for line in open(f"/proc/{p}/status"):
                if line.startswith("VmRSS:"):
                    tot += int(line.split()[1])
        except OSError:
            return None
    return round(tot / 1024, 1)


def minute_row(minute, t_end, events, attack_active, pids):
    fr = [e for e in events if e.get("src") == "receiver" and e.get("kind") == "frame"]
    ws = [e for e in events if e.get("src") == "sender" and e.get("kind") == "window"]
    v = {}
    for f in fr:
        v[f["verdict"]] = v.get(f["verdict"], 0) + 1
    lost = sum(w.get("counts", {}).get("lost", 0) for w in ws)
    lat = sorted(f["latency_ms"] for f in fr if f["verdict"] == "ok" and f.get("latency_ms") is not None)
    temps = [w["temp_c"] for w in ws if w.get("temp_c") is not None]
    fa = sum(1 for w in ws if w.get("threat", 0) >= 0.5 and not attack_active(w["t"]))
    rej = sum(n for k, n in v.items() if k != "ok")
    return dict(minute=minute, t_end=round(t_end, 1), ok=v.get("ok", 0), lost=lost, rejected=rej,
                tag_mismatch=v.get("tag-mismatch", 0), replay=v.get("replay", 0), malformed=v.get("malformed", 0),
                late=v.get("late", 0), stale_epoch=v.get("stale-epoch", 0),
                latency_ms_median=lat[len(lat) // 2] if lat else None,
                latency_ms_p95=lat[int(len(lat) * 0.95)] if lat else None,
                fps_mean=round(statistics.mean(w.get("fps", 0) for w in ws), 2) if ws else None,
                modes="".join(sorted({w["mode"][1] for w in ws})), threat_max=max((w.get("threat", 0) for w in ws),
                                                                                  default=None),
                false_alarm_windows=fa, windows=len(ws),
                rekeys=sum(1 for e in events if e.get("kind") == "rekey"),
                epoch=max((w.get("epoch", 0) for w in ws), default=None),
                temp_c=round(statistics.mean(temps), 1) if temps else None, rss_mb=rss_mb(pids), attack="")


def summarise(out):
    rows = list(csv.DictReader(open(out / "minutes.csv", newline="")))
    if not rows:
        raise SystemExit("minutes.csv is empty")
    num = lambda r, k: float(r[k]) if r.get(k) not in ("", None, "None") else None
    tot = lambda k: int(sum(num(r, k) or 0 for r in rows))
    first, last = rows[:60], rows[-60:]

    def mean_of(rs, k):
        v = [num(r, k) for r in rs if num(r, k) is not None]
        return round(statistics.mean(v), 2) if v else None
    calm = [r for r in rows if not r["attack"]]
    # Bug #95: "rejected" in minutes.csv counts every frame not shown, including "late" ones (valid tag, but older
    # than the newest frame shown: benign reordering). Only tag failures, replays, malformed and stale-epoch frames
    # are evidence of an attack, so the calm-minute check uses those; late frames are reported on their own.
    attack_like = lambda r: sum(num(r, k) or 0 for k in ("tag_mismatch", "replay", "malformed", "stale_epoch"))
    worst = max(rows, key=lambda r: attack_like(r) if not r["attack"] else -1)
    s = dict(minutes=len(rows), hours=round(len(rows) / 60, 2), frames_ok=tot("ok"), frames_lost=tot("lost"),
             rejected_total=tot("rejected"), rejected_in_calm_minutes=int(sum(attack_like(r) for r in calm)),
             late_in_calm_minutes=int(sum(num(r, "late") or 0 for r in calm)),
             false_alarm_windows=tot("false_alarm_windows"), windows=tot("windows"), rekeys=tot("rekeys"),
             last_epoch=num(rows[-1], "epoch"), attack_minutes=len(rows) - len(calm),
             fps_first_hour=mean_of(first, "fps_mean"), fps_last_hour=mean_of(last, "fps_mean"),
             latency_median_first_hour=mean_of(first, "latency_ms_median"),
             latency_median_last_hour=mean_of(last, "latency_ms_median"),
             temp_first_hour=mean_of(first, "temp_c"), temp_last_hour=mean_of(last, "temp_c"),
             temp_max=max((num(r, "temp_c") for r in rows if num(r, "temp_c") is not None), default=None),
             rss_first_mb=num(rows[0], "rss_mb"), rss_last_mb=num(rows[-1], "rss_mb"),
             worst_calm_minute=worst["minute"], worst_calm_minute_rejected=attack_like(worst))
    md = [f"# Soak run: {out.name} (X35)", "", "| Measure | Value |", "|---|---|"]
    md += [f"| {k} | {v} |" for k, v in s.items()]
    md += ["", "Rejected frames in calm minutes (tag mismatch, replay, malformed, stale epoch) must be 0; late frames "
           "(valid, but overtaken by a newer frame) come from benign reordering and are listed apart; fps and latency in the last "
           "hour should match the first hour; memory should not grow."]
    (out / "summary.json").write_text(json.dumps(s, indent=1))
    (out / "summary.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return s


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hours", type=float, default=24.0)
    ap.add_argument("--rekey-min", type=float, default=10.0, help="operator rekey every N minutes (0 = never)")
    ap.add_argument("--attack-every", type=float, default=0.0, help="one attack every N minutes (0 = none)")
    ap.add_argument("--policy", default="threshold", choices=["fixed", "threshold", "bandit"])
    ap.add_argument("--base-port", type=int, default=47400)
    ap.add_argument("--external-sender", metavar="BOARD_IP")
    ap.add_argument("--attacker", metavar="ATTACKER_IP")
    ap.add_argument("--board-max-mode", default="E5", choices=["E4", "E5"])
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--out")
    ap.add_argument("--summarise", metavar="FOLDER")
    a = ap.parse_args(argv)
    if a.summarise:
        summarise(Path(a.summarise))
        return 0
    if a.attacker and not a.external_sender:
        raise SystemExit("--attacker needs --external-sender")
    out = Path(a.out or (ROOT / "sim_out" / "runs" / "board_soak" if a.external_sender else
                         ROOT / "sim_out" / "soak" / "sim"))      # board: saved by save_board_day.py
    out.mkdir(parents=True, exist_ok=True)
    bp = a.base_port
    sets = [f"link.video_in={bp}", f"link.video_out={bp + 1}", f"link.fb_in={bp + 2}", f"link.fb_out={bp + 3}",
            f"link.control={bp + 4}", f"link.sender_control={bp + 5}", f"link.bus=[{bp + 10}]",
            f"sender.policy='{a.policy}'", f"defence.memory_file='{out / 'bandit_memory.json'}'"] + a.set
    me = sc_mod.local_ip_towards(a.attacker) if a.attacker else None
    if a.attacker:
        sets += [f"link.host='{a.attacker}'", "link.bus_host='127.0.0.1'"]
        print("\nOn the ATTACKER machine (Pi 5 or laptop), start this first:\n  "
              + sc_mod.attacker_command(bp, me, a.external_sender, dashboard=False).replace("py -m", "python3 -m"))
    if a.external_sender:
        sets += ["link.bind_host='0.0.0.0'", f"link.sender_host='{a.external_sender}'",
                 f"defence.max_mode='{a.board_max_mode}'"]
    args = [x for s in sets for x in ("--set", s)]
    cfg = config.load(overrides=sets)
    log = BusLogger(bp + 10, host="0.0.0.0" if a.external_sender else "127.0.0.1")
    nodes = ("receiver",) if a.attacker else ("channel", "receiver") if a.external_sender else \
        ("channel", "receiver", "sender")
    procs = [subprocess.Popen([sys.executable, "-m", f"link.{n}"] + args, cwd=ROOT, stdout=subprocess.DEVNULL)
             for n in nodes]
    (out / "soak_meta.json").write_text(json.dumps(dict(experiment="X35 soak", hours=a.hours, rekey_min=a.rekey_min,
                                                        attack_every_min=a.attack_every, board=a.external_sender,
                                                        attacker=a.attacker, started=time.ctime()), indent=1))
    attacks = []                                         # (start, end) times of attacks, for false alarms

    def attack_active(t, slack=None):
        slack = cfg["defence"]["hold_s"] + 2 if slack is None else slack
        return any(s <= t <= e + slack for s, e in attacks)
    try:
        if a.external_sender:
            print("\nStart a NEW sender on the board now (same ports as this run):\n  "
                  + sc_mod.board_command(bp, a.policy, laptop=a.attacker or "<LAPTOP IP>", extra_sets=a.set,
                                         bus_host=me) + "\nWaiting for the board's first report ...", flush=True)
            sc_mod.wait_for_fresh_sender(log, 600)
        t0 = time.time()
        end = t0 + a.hours * 3600
        next_rekey = t0 + a.rekey_min * 60 if a.rekey_min else None
        next_attack = t0 + a.attack_every * 60 if a.attack_every else None
        k_attack, minute, pending = 0, 0, []
        f = open(out / "minutes.csv", "w", newline="")
        wr = csv.DictWriter(f, fieldnames=COLS)
        wr.writeheader()
        minute_end, this_attack, next_label = t0 + 60, "", ""
        print(f"soak running until {time.ctime(end)}; rows in {out / 'minutes.csv'}", flush=True)
        while time.time() < end:
            time.sleep(2.0)
            if any(p.poll() is not None for p in procs):
                raise RuntimeError("a node exited early; run it alone to see the error")
            now = time.time()
            pending += log.drain()
            if now >= minute_end:                        # close the minute first, then start this minute's steps
                cut = [e for e in pending if e.get("t", 0) < minute_end]
                pending = [e for e in pending if e.get("t", 0) >= minute_end]
                minute += 1
                row = minute_row(minute, minute_end - t0, cut, attack_active, [p.pid for p in procs])
                row["attack"] = this_attack
                wr.writerow(row)
                f.flush()
                if minute % 10 == 0:
                    print(f"  minute {minute}: ok {row['ok']}, rejected {row['rejected']}, fps {row['fps_mean']}, "
                          f"temp {row['temp_c']}, epoch {row['epoch']}", flush=True)
                minute_end += 60
                this_attack, next_label = next_label, ""
            if next_rekey and now >= next_rekey:
                wire.send_control(cfg, "sender_control", cmd="rekey")
                next_rekey += a.rekey_min * 60
            if next_attack and now >= next_attack:
                typ = ATTACKS[k_attack % len(ATTACKS)]
                wire.send_control(cfg, "control", cmd="attack", type=typ, duration=6, rate=1.0)
                attacks.append((now, now + 6))
                this_attack = typ
                if now + 6 + cfg["defence"]["hold_s"] + 2 > minute_end:    # its tail falls in the next minute
                    next_label = typ
                k_attack += 1
                next_attack += a.attack_every * 60
        f.close()
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            p.wait()
        log.close()
    if (out / "minutes.csv").exists():
        summarise(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
