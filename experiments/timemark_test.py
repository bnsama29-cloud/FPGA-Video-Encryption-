"""Authenticated capture time and event markers (journal experiment X36): tamper matrix, cost, live timeline.

    python experiments/timemark_test.py                         # tamper matrix + cost, no network (~1 min)
    python experiments/timemark_test.py --live                  # + 70 s live link run with markers, timeline export
    python experiments/timemark_test.py --live --external-sender <BOARD IP>   # the board adds the marks

The time mark (software/link/timemark.py, docs/INTERFACES.md §10) is an APP12 segment the ARM adds to each frame:
capture time, clock source, event markers, and an Ascon tag bound to the frame's own tag and counter.
Part 1, tamper matrix: --frames frames per mode (E2, E5) are encoded and marked; each attack below is applied to
every frame and the frame is judged as the receiver judges it (software/link/receiver.py :: handle_frame:
split off the mark, frame tag + decryption, then the mark's tag with the same key, session and counter):
    none            the honest frame                                           must be accepted
    time +1 s       capture time changed                                       must be rejected
    marker value    one marker's value changed                                 must be rejected
    marker added    a marker appended (length fixed up)                        must be rejected
    marker removed  a marker deleted (length fixed up)                         must be rejected
    moved           the mark of frame i put on frame i+1                       must be rejected
    tag bit         one random bit of the mark's tag flipped                   must be rejected
    wrong key       mark made with another key                                 must be rejected
    stripped        the mark removed (receiver in "require" mode)              must be rejected
Part 2, cost: bytes added with 0, 1 and 8 markers, and the time to attach and to verify one mark on this host.
Part 3, --live: experiments/scenario.py with scenarios/timemark.json, sender.timemark = true and
receiver.timemark = require: markers sent against markers received, capture-to-arrival time (median, p95), no
frame rejected outside the attack; then link.timeline exports timeline.csv and markers.csv.
Writes sim_out/timemark/timemark.json and .md (and the live run in sim_out/runs/timemark[_board]/).
"""
import argparse
import json
import random
import statistics
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "software")]
from link import timemark as tm             # noqa: E402
from link.fastrx import receive_frame       # noqa: E402
from link.sources import open_source        # noqa: E402
from model import hw                        # noqa: E402
from model.container import parse_jpeg      # noqa: E402

KEY = bytes(range(16))
SID = 0x5EC0_7133_0001
OUT = ROOT / "sim_out" / "timemark"
ATTACKS = ["none", "time +1 s", "marker value", "marker added", "marker removed", "moved", "tag bit", "wrong key",
           "stripped"]


def accept(jpeg, key, require=True):
    """The receiver's decision on one frame (handle_frame without the replay and epoch bookkeeping)."""
    frame, mark = tm.split(jpeg)
    r = receive_frame(frame, key)
    if not r.ok:
        return False
    if mark is None:
        return not require
    _, _, sid, ctr, ftag = parse_jpeg(frame).secure()
    return tm.verify(mark, key, sid, ctr, ftag) is not None


def _replace_mark(jpeg, payload):
    frame, _ = tm.split(jpeg)
    segs = tm._header_segments(frame)
    at = segs[0][1] if segs and segs[0][2] == 0xE0 else 2
    return frame[:at] + b"\xff\xec" + (len(payload) + 2).to_bytes(2, "big") + payload + frame[at:]


def attacked(kind, frames, marked, i, rng):
    j = marked[i]
    _, p = tm.split(j)
    if kind == "none":
        return j
    if kind == "time +1 s":
        cap = struct.unpack(">Q", p[6:14])[0] + 1_000_000
        return _replace_mark(j, p[:6] + struct.pack(">Q", cap) + p[14:])
    if kind == "marker value":
        return _replace_mark(j, p[:18] + bytes([p[18] ^ 1]) + p[19:])
    if kind == "marker added":
        n = p[14]
        body = p[:14] + bytes([n + 1]) + p[15:15 + tm.MARKER.size * n] + tm.MARKER.pack(1, 9, 99, 0)
        return _replace_mark(j, body + p[-tm.TAG_LEN:])
    if kind == "marker removed":
        n = p[14]
        body = p[:14] + bytes([n - 1]) + p[15:15 + tm.MARKER.size * (n - 1)]
        return _replace_mark(j, body + p[-tm.TAG_LEN:])
    if kind == "moved":
        _, p_next = tm.split(marked[(i + 1) % len(marked)])
        return _replace_mark(j, p_next)
    if kind == "tag bit":
        b = bytearray(p)
        k = len(b) - tm.TAG_LEN + rng.randrange(tm.TAG_LEN)
        b[k] ^= 1 << rng.randrange(8)
        return _replace_mark(j, bytes(b))
    if kind == "wrong key":
        return tm.attach(frames[i], bytes(16), 1_700_000_000_000_000 + i, 1, [(1, 5), (2, 1)])
    if kind == "stripped":
        return tm.split(j)[0]
    raise ValueError(kind)


def tamper_matrix(size, modes, n, source, seed=1):
    w, h = size
    src = open_source(source, w, h, loop=True)
    imgs = [src.read() for _ in range(n)]
    rng = random.Random(seed)
    rows = []
    for mode in modes:
        frames = []
        for i, rgb in enumerate(imgs):
            j = hw.encode_frame_v3(rgb, 75, mode, KEY, i + 1, SID)["jpeg"]
            frames.append(hw.arm_shuffle(j, KEY, SID, i + 1) if mode == hw.MODE_E5 else j)
        marked = [tm.attach(f, KEY, 1_700_000_000_000_000 + 100_000 * i, 1, [(1, 5), (2, 1)])
                  for i, f in enumerate(frames)]
        for kind in ATTACKS:
            acc = sum(accept(attacked(kind, frames, marked, i, rng), KEY) for i in range(n))
            rows.append(dict(mode=f"E{mode}", attack=kind, frames=n, accepted=acc,
                             expected="all accepted" if kind == "none" else "all rejected",
                             ok=(acc == n) if kind == "none" else (acc == 0)))
    return rows, frames


def cost(frames, reps=200):
    f = frames[0]
    _, _, sid, ctr, ftag = parse_jpeg(f).secure()
    out = []
    for nm in (0, 1, 8):
        markers = [(1, k) for k in range(nm)]
        t0 = time.perf_counter()
        for _ in range(reps):
            m = tm.attach(f, KEY, 1_700_000_000_000_000, 1, markers)
        t1 = time.perf_counter()
        _, p = tm.split(m)
        for _ in range(reps):
            tm.verify(p, KEY, sid, ctr, ftag)
        t2 = time.perf_counter()
        out.append(dict(markers=nm, bytes_added=len(m) - len(f), attach_us=round(1e6 * (t1 - t0) / reps, 1),
                        verify_us=round(1e6 * (t2 - t1) / reps, 1)))
    return out


def live(external_sender=None, board_max_mode="E5", base_port=47500):
    sys.path.insert(0, str(ROOT / "experiments"))
    import scenario as sc_mod
    from link import timeline
    out = ROOT / "sim_out" / "runs" / ("board_timemark" if external_sender else "timemark")
    sets = ["sender.timemark=true", "sender.clock='ntp'", "receiver.timemark='require'"]
    s = sc_mod.run(ROOT / "experiments" / "scenarios" / "timemark.json", "threshold", out, base_port=base_port,
                   extra_sets=sets, quiet=True, external_sender=external_sender, board_max_mode=board_max_mode)
    frames, markers = timeline.load(out / "events.jsonl")
    timeline.main([str(out / "events.jsonl")])
    ev = [json.loads(line) for line in open(out / "events.jsonl")]
    sent = {e["seq"]: e["marker"] for e in ev if e.get("kind") == "marker_sent"}
    got = {m["seq"] for m in markers}
    lat = sorted(f["capture_latency_ms"] for f in frames if f["capture_latency_ms"] is not None)
    kinds = {}
    for m in markers:
        kinds[m["kind"]] = kinds.get(m["kind"], 0) + 1
    return dict(run=str(out), frames_with_mark=len(frames), frames=s["frames"], markers_received=kinds,
                markers_sent=len(sent), markers_lost=sorted(f"{q}:{k}" for q, k in sent.items() if q not in got),
                capture_latency_ms_median=lat[len(lat) // 2] if lat else None,
                capture_latency_ms_p95=lat[int(len(lat) * 0.95)] if lat else None,
                false_alarm_windows=s["false_alarm_windows"], mitigated=s["mitigated_episodes"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--size", default="320x240")
    ap.add_argument("--modes", type=int, nargs="+", default=[2, 5])
    ap.add_argument("--frames", type=int, default=20)
    ap.add_argument("--source", default="synthetic")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--external-sender", metavar="BOARD_IP")
    ap.add_argument("--board-max-mode", default="E5", choices=["E4", "E5"])
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    w, h = map(int, a.size.lower().split("x"))
    rows, frames = tamper_matrix((w, h), a.modes, a.frames, a.source)
    c = cost(frames)
    res = dict(size=a.size, tamper=rows, cost=c, all_ok=all(r["ok"] for r in rows))
    if a.live or a.external_sender:
        res["live"] = live(a.external_sender, a.board_max_mode)
    md = ["# Authenticated capture time and markers (X36)", "", f"{a.size}, {a.frames} frames per mode and attack.",
          "", "| Mode | Attack | Accepted | Expected | Pass |", "|---|---|---|---|---|"]
    md += [f"| {r['mode']} | {r['attack']} | {r['accepted']}/{r['frames']} | {r['expected']} | "
           f"{'yes' if r['ok'] else 'NO'} |" for r in rows]
    md += ["", "| Markers | Bytes added | Attach (us) | Verify (us) |", "|---|---|---|---|"]
    md += [f"| {x['markers']} | {x['bytes_added']} | {x['attach_us']} | {x['verify_us']} |" for x in c]
    if "live" in res:
        L = res["live"]
        md += ["", f"Live run ({L['run']}): {L['frames_with_mark']} frames with a verified capture time, frames "
               f"{L['frames']}; markers sent {L['markers_sent']}, received {L['markers_received']}, lost "
               f"{L['markers_lost'] or 'none'} (markers raised during the attack ride on later frames until "
               f"acknowledged); capture to arrival median "
               f"{L['capture_latency_ms_median']} ms, p95 {L['capture_latency_ms_p95']} ms; attack mitigated "
               f"{L['mitigated']}; false-alarm windows {L['false_alarm_windows']}."]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "timemark.json").write_text(json.dumps(res, indent=1))
    (out / "timemark.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 0 if res["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
