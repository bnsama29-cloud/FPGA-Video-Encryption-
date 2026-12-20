"""Video timeline from a run's telemetry: authenticated capture times and event markers (journal idea X36).

    python -m link.timeline sim_out/runs/timemark/events.jsonl                       # -> timeline.csv, markers.csv
    python -m link.timeline events.jsonl --align sensor.csv --time-col unix_s --tolerance-ms 50

Every accepted frame whose time mark verified (software/link/timemark.py) has, in the receiver's "frame" event,
the capture time the sender authenticated, and every marker an event of its own. This turns them into
    timeline.csv  one row per accepted frame: frame counter, capture time (Unix us and ISO, sender clock),
                  arrival time (receiver clock), capture-to-arrival ms, mode, clock source
    markers.csv   one row per event marker: first frame that carried it, the event's own time (capture time
                  minus the age the sender authenticated), kind, value, sequence number
--align joins another time series (a CSV with a Unix-seconds column, e.g. a door sensor, a PIR detector,
GPS, the Pi 5's temperature) to the video: for every row of that CSV the frame captured nearest in time (within
--tolerance-ms) is added, so the other data and the video can be read side by side offline. The same events
arrive on the telemetry bus while the link runs, so a live consumer can do this online.
Writes next to the events file (or --out).
"""
import argparse
import bisect
import csv
import json
from datetime import datetime, timezone
from pathlib import Path


def iso(us):
    return datetime.fromtimestamp(us / 1e6, timezone.utc).isoformat(timespec="microseconds")


def load(events_path):
    frames, markers = [], []
    for line in open(events_path):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("src") != "receiver":
            continue
        if e.get("kind") == "frame" and e.get("verdict") == "ok" and e.get("capture_us") is not None:
            frames.append(dict(ctr=e["ctr"], capture_us=e["capture_us"], capture_iso=iso(e["capture_us"]),
                               arrival_unix_s=round(e["t"], 6), capture_latency_ms=e.get("capture_latency_ms"),
                               mode=e.get("mode"), clock=e.get("clock"), epoch=e.get("epoch")))
        elif e.get("kind") == "marker":
            t_us = e.get("time_us", e["capture_us"])
            markers.append(dict(ctr=e["ctr"], time_us=t_us, time_iso=iso(t_us), kind=e.get("marker"),
                                value=e.get("value"), seq=e.get("seq")))
    return frames, markers


def write_csv(rows, path, cols=None):
    cols = cols or (list(rows[0]) if rows else ["ctr"])
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def align(frames, other_csv, time_col, tol_ms):
    """Rows of other_csv with the nearest frame (by capture time) added."""
    caps = sorted((f["capture_us"], f) for f in frames)
    keys = [c for c, _ in caps]
    out = []
    for r in csv.DictReader(open(other_csv, newline="")):
        try:
            t_us = float(r[time_col]) * 1e6
        except (KeyError, ValueError):
            continue
        i = bisect.bisect_left(keys, t_us)
        best = min((j for j in (i - 1, i) if 0 <= j < len(keys)), key=lambda j: abs(keys[j] - t_us), default=None)
        if best is not None and abs(keys[best] - t_us) <= tol_ms * 1e3:
            f = caps[best][1]
            r = dict(r, frame_ctr=f["ctr"], frame_capture_iso=f["capture_iso"],
                     offset_ms=round((t_us - keys[best]) / 1e3, 3))
        else:
            r = dict(r, frame_ctr="", frame_capture_iso="", offset_ms="")
        out.append(r)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("events", type=Path)
    ap.add_argument("--out", type=Path, help="folder (default: next to the events file)")
    ap.add_argument("--align", type=Path, help="another time series (CSV) to join to the video")
    ap.add_argument("--time-col", default="unix_s")
    ap.add_argument("--tolerance-ms", type=float, default=100.0)
    a = ap.parse_args(argv)
    out = a.out or a.events.parent
    out.mkdir(parents=True, exist_ok=True)
    frames, markers = load(a.events)
    write_csv(frames, out / "timeline.csv")
    write_csv(markers, out / "markers.csv", ["ctr", "time_us", "time_iso", "kind", "value", "seq"])
    print(f"{len(frames)} frames with an authenticated capture time, {len(markers)} markers -> {out}")
    if a.align:
        rows = align(frames, a.align, a.time_col, a.tolerance_ms)
        write_csv(rows, out / f"{a.align.stem}_aligned.csv")
        print(f"{sum(1 for r in rows if r['frame_ctr'] != '')}/{len(rows)} rows of {a.align.name} matched a frame")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
