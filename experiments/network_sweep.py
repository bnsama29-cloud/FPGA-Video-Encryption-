"""Attack detection under bad networks (journal experiment X33): loss x jitter grid, false alarms and reaction.

    python experiments/network_sweep.py                                         # simulation, 8 levels, ~20 min
    python experiments/network_sweep.py --loss 0 0.05 --jitter 0 --end 60       # smoke test
    python experiments/network_sweep.py --external-sender <BOARD IP>            # board as camera (new sender per level)
    python experiments/network_sweep.py --external-sender <BOARD IP> --attacker <PI 5 IP>   # Pi 5 as the attacker
    python experiments/network_sweep.py --netem-label wifi_5ghz --loss 0 --jitter 0 --external-sender <BOARD IP>
        (the impairment comes from the real network or from netem on the Pi 5, software/system/pi5/netem.sh;
         the channel adds none and the label names the condition in the table)
    python experiments/network_sweep.py --summarise sim_out/network_sweep/sim     # table only

The attack table so far (X3) was taken on a clean link. A reviewer will ask whether the defence still tells an
attack from a bad network: lost and late packets also make frames fail. For every level (benign loss rate x
jitter) this writes a scenario that first sets the channel's benign impairment (the channel node's "impair"
command: per-fragment loss, delay, Gaussian jitter, reordering), leaves a calm stretch, then runs bitflip,
splice, replay, downgrade and inject once each, 25 s apart, with calm stretches between them, and runs it with
experiments/scenario.py. Per level the table gives: attacks mitigated, mean time to mitigate, the receiver's
first rejection, false-alarm windows over calm windows (the number that matters), frames ok / lost and the
latency median. With the board as sender, start the new board command printed before each level (as in
repeat_runs.py; bug #50: a stale sender is refused).
Writes <out>/<level>/ (one scenario run each), <out>/table.md, table.csv and sweep.json; <out> is
sim_out/network_sweep/sim, or sim_out/runs/board_network_sweep with the board (saved by save_board_day.py).
"""
import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
import scenario as sc_mod      # noqa: E402

ATTACKS = ["bitflip", "splice", "replay", "downgrade", "inject"]


def level_name(loss, jitter, delay, reorder, label=None):
    if label:
        return label
    return f"loss{loss:g}_jit{jitter:g}" + (f"_del{delay:g}" if delay else "") + (f"_reo{reorder:g}" if reorder else "")


def make_scenario(loss, jitter, delay, reorder, end_s, impair=True, spacing=25, first=20, duration=6):
    steps = []
    if impair:
        steps.append({"at": 0.5, "impair": dict(loss=loss, delay_ms=delay, jitter_ms=jitter, reorder=reorder)})
    t = first
    for a in ATTACKS:
        if t + duration + 5 > end_s:
            break
        steps.append({"at": t, "attack": a, "duration": duration})
        t += spacing
    return {"name": "network_sweep", "end_s": end_s, "steps": steps,
            "about": f"benign loss {loss}, jitter {jitter} ms, delay {delay} ms, reorder {reorder}; "
                     f"one attack of each kind {spacing} s apart"}


def row_of(name, s, loss, jitter):
    eps = s.get("episodes", [])
    rej = [e["rx_first_rejection_s"] for e in eps if e.get("rx_first_rejection_s") is not None]
    fr = s.get("frames", {})
    total = sum(fr.values()) or 1
    return dict(level=name, loss=loss, jitter_ms=jitter, attacks=len(eps), mitigated=s.get("mitigated_episodes"),
                mean_time_to_mitigate_s=s.get("mean_time_to_mitigate_s"),
                mean_first_rejection_s=round(sum(rej) / len(rej), 3) if rej else None,
                false_alarm_windows=s.get("false_alarm_windows"), calm_windows=s.get("calm_windows"),
                frames_ok_share=round(fr.get("ok", 0) / total, 4), frames=fr,
                latency_ms_median=s.get("latency_ms_median"))


def write(rows, out, title):
    md = [f"# {title}", "",
          "| Level | Loss | Jitter (ms) | Mitigated | Time to mitigate (s) | First rejection (s) | False alarms / calm "
          "windows | Frames ok | Latency median (ms) |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['level']} | {r['loss']} | {r['jitter_ms']} | {r['mitigated']} | {r['mean_time_to_mitigate_s']} "
                  f"| {r['mean_first_rejection_s']} | {r['false_alarm_windows']} / {r['calm_windows']} "
                  f"| {r['frames_ok_share']} | {r['latency_ms_median']} |")
    md += ["", "False alarms are windows outside every attack (plus the hold time) where the sender's threat score "
           "reached 0.5. Lost frames under benign loss are expected; they must not count as an attack."]
    out.mkdir(parents=True, exist_ok=True)
    (out / "table.md").write_text("\n".join(md) + "\n")
    with open(out / "table.csv", "w", newline="") as f:
        cols = [k for k in rows[0] if k != "frames"] if rows else []
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    (out / "sweep.json").write_text(json.dumps(rows, indent=1))
    print("\n".join(md))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--loss", type=float, nargs="+", default=[0.0, 0.02, 0.05, 0.10])
    ap.add_argument("--jitter", type=float, nargs="+", default=[0.0, 20.0], help="ms (Gaussian sigma)")
    ap.add_argument("--delay", type=float, default=20.0, help="fixed one-way delay added by the channel, ms")
    ap.add_argument("--reorder", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=150.0, help="seconds per level (5 attacks need about 150)")
    ap.add_argument("--policy", default="threshold", choices=["fixed", "threshold", "bandit"])
    ap.add_argument("--base-port", type=int, default=47300)
    ap.add_argument("--external-sender", metavar="BOARD_IP")
    ap.add_argument("--attacker", metavar="ATTACKER_IP", help="the channel runs on this machine (Pi 5 or laptop)")
    ap.add_argument("--board-max-mode", default="E5", choices=["E4", "E5"])
    ap.add_argument("--netem-label", help="the impairment is real (Wi-Fi, netem): no channel impair, this label")
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--out")
    ap.add_argument("--summarise", metavar="FOLDER")
    a = ap.parse_args(argv)
    if a.summarise:
        rows = []
        for d in sorted(p for p in Path(a.summarise).iterdir() if (p / "summary.json").exists()):
            s = json.loads((d / "summary.json").read_text())
            lv = s.get("level", {})
            rows.append(row_of(d.name, s, lv.get("loss"), lv.get("jitter_ms")))
        write(rows, Path(a.summarise), f"Network sweep: {Path(a.summarise).name}")
        return 0
    # board runs go to sim_out/runs/board_* so save_board_day.py commits them with the board day
    out = Path(a.out or (ROOT / "sim_out" / "runs" / "board_network_sweep" if a.external_sender else
                         ROOT / "sim_out" / "network_sweep" / "sim"))
    out.mkdir(parents=True, exist_ok=True)
    grid = [(0.0, 0.0)] if a.netem_label else [(l, j) for l in a.loss for j in a.jitter]
    rows = []
    for k, (loss, jit) in enumerate(grid):
        name = level_name(loss, jit, a.delay if not a.netem_label else 0, a.reorder, a.netem_label)
        sc = make_scenario(loss, jit, a.delay, a.reorder, a.end, impair=not a.netem_label)
        sc_path = out / name / "scenario.json"
        sc_path.parent.mkdir(parents=True, exist_ok=True)
        sc_path.write_text(json.dumps(sc, indent=1))
        print(f"\n=== level {k + 1}/{len(grid)}: {name} ===", flush=True)
        s = sc_mod.run(sc_path, a.policy, out / name, base_port=a.base_port, extra_sets=a.set, quiet=True,
                       external_sender=a.external_sender, board_max_mode=a.board_max_mode, attacker=a.attacker)
        s["level"] = dict(loss=loss, jitter_ms=jit, delay_ms=a.delay, reorder=a.reorder, label=a.netem_label)
        (out / name / "summary.json").write_text(json.dumps(s, indent=2))
        rows.append(row_of(name, s, loss, jit))
    write(rows, out, f"Network sweep: {out.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
