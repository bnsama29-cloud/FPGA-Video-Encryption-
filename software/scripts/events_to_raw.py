"""Write a real event recording as an EVT 2.0 RAW file for the board replay (N10 with real data).

    python software/scripts/events_to_raw.py --dvsgesture D:/data/ibmGestureTest.tar.gz --out rec.raw
    python software/scripts/events_to_raw.py --dvsgesture D:/data/DVSGesture --user 24 --lighting led --seconds 2

Source: DVS Gesture (IBM, 128 x 128), the official archive ibmGestureTest.tar.gz (or ibmGestureTrain.tar.gz) from
figshare, read without unpacking, or a folder where it was unpacked (Tonic's layout, ibmGestureTest/userNN_<light>/
<gesture>.npy). Tonic 1.7.0's conversion is used: columns x, y, p, t with t in ms, times 1000 = µs.

The samples of one recording session (user, lighting) are joined in gesture order, each shifted to start 100 ms
after the previous one ends, the first at t = 10 ms; then the first --seconds of that are kept (the board's
golden-model check runs on the ARM at about 1.5 ms per event, so 1 s of DVS Gesture takes 1-3 min per run).
The events are encoded with neuro.evt2.encode (canonical EVT 2.0, TIME_HIGH every T µs) and written with
neuro.evt2.write_raw. Prints the session, the number of events, the span and the event rate.
"""
import argparse
import io
import re
import sys
import tarfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # software/, for `neuro`
from neuro import evt2                                           # noqa: E402
from neuro.geometry import SENSORS                               # noqa: E402

SESSION = re.compile(r"(ibmGesture(?:Train|Test))/(user(\d+)_([A-Za-z_]+))/(\d+)\.npy$")


def _sessions(src):
    """{(split, session): {gesture: loader}} from an archive or a folder."""
    out = {}
    src = Path(src)
    if src.is_dir():
        for p in sorted(src.rglob("*.npy")):
            m = SESSION.search(p.as_posix())
            if m:
                out.setdefault((m.group(1), m.group(2)), {})[int(m.group(5))] = (lambda p=p: np.load(p))
        return out, None
    tf = tarfile.open(src, "r:gz")
    for mem in tf:
        m = SESSION.search(mem.name)
        if m and mem.isfile():
            out.setdefault((m.group(1), m.group(2)), {})[int(m.group(5))] = mem
    return out, tf


def _load(item, tf):
    if tf is None:
        return item()
    return np.load(io.BytesIO(tf.extractfile(item).read()))


def to_events(arr):
    """Tonic 1.7.0 DVSGesture.__getitem__: columns x, y, p, t; t *= 1000 (ms -> µs)."""
    a = np.asarray(arr)
    ev = np.zeros(len(a), dtype=evt2.EVENT_DTYPE)
    ev["x"], ev["y"] = a[:, 0], a[:, 1]
    ev["p"] = (a[:, 2] > 0).astype(ev["p"].dtype)
    ev["t"] = np.rint(a[:, 3].astype(np.float64) * 1000).astype(np.int64)
    return ev[np.argsort(ev["t"], kind="stable")]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dvsgesture", required=True, help="ibmGestureTest.tar.gz / ibmGestureTrain.tar.gz or a folder")
    ap.add_argument("--user", type=int, default=None, help="subject number (default: the first session found)")
    ap.add_argument("--lighting", default=None, help="e.g. fluorescent, led, lab, natural (default: first)")
    ap.add_argument("--seconds", type=float, default=1.0, help="keep this much of the joined recording")
    ap.add_argument("--T", type=int, default=1024, help="TIME_HIGH step in µs (the replay's packet duration)")
    ap.add_argument("--out", default="dvsgesture.raw")
    a = ap.parse_args()

    sessions, tf = _sessions(a.dvsgesture)
    if not sessions:
        raise SystemExit(f"no DVS Gesture samples (ibmGesture*/userNN_<light>/<n>.npy) in {a.dvsgesture}")
    keys = sorted(k for k in sessions
                  if (a.user is None or int(re.match(r"user(\d+)", k[1]).group(1)) == a.user)
                  and (a.lighting is None or k[1].split("_", 1)[1].lower() == a.lighting.lower()))
    if not keys:
        raise SystemExit(f"no session for user {a.user} / lighting {a.lighting}; found: "
                         + ", ".join(f"{s}/{n}" for s, n in sorted(sessions)))
    split, name = keys[0]
    parts, t_next = [], 10_000
    for g in sorted(sessions[(split, name)]):
        ev = to_events(_load(sessions[(split, name)][g], tf))
        if len(ev) == 0:
            continue
        ev["t"] = ev["t"].astype(np.int64) - int(ev["t"][0]) + t_next     # int64: t is unsigned in EVENT_DTYPE
        parts.append(ev)
        t_next = int(ev["t"][-1]) + 100_000
        if t_next - 10_000 > a.seconds * 1e6:
            break
    ev = np.concatenate(parts)
    ev = ev[ev["t"] < 10_000 + a.seconds * 1e6]
    geom = SENSORS["dvsgesture"]
    if ev["x"].max() >= geom.W or ev["y"].max() >= geom.H:
        raise SystemExit("event outside the 128 x 128 sensor: not a DVS Gesture recording")
    words = evt2.encode(ev, a.T)
    evt2.write_raw(a.out, words, geom)
    span = (int(ev["t"][-1]) - int(ev["t"][0])) / 1e6
    print(f"{split}/{name}: {len(ev)} events over {span:.3f} s ({len(ev) / max(span, 1e-9) / 1e3:.0f} k ev/s), "
          f"{len(words)} words -> {a.out}")


if __name__ == "__main__":
    main()
