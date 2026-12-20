"""How many camera streams can one receiver verify, decrypt and decode? (journal experiment X34)

    python experiments/receiver_capacity.py                                  # 320x240, 640x480, 1280x720; E2, E5
    python experiments/receiver_capacity.py --sizes 1920x1088 --modes 0 2 4 5 --frames 60
    python3 experiments/receiver_capacity.py --label pi5                      # on the Raspberry Pi 5 (edge receiver)

The papers so far measured the sender (FPGA, ARM). A deployment has many cameras and one receiver, so the
receiver side bounds the system: per frame it checks the Ascon tag, un-permutes the E5 segments, decrypts the
selected bits (software/link/fastrx.py, C where a compiler exists, else the golden model) and decodes the
plain JPEG to pixels (OpenCV, as a viewer would). This script encodes --frames frames of --source per size and
mode with the C software encoder (bit-exact with the FPGA, software/system/arm/sw_encoder.py; golden model
if no compiler), then times, per frame and single-threaded:
    verify      tag check + decryption, plain JPEG out (fastrx.receive_frame)
    decode      cv2.imdecode of the plain JPEG
and reports frames per second for verify alone and verify + decode, and the number of cameras one core can
serve at 15 and 30 fps (floor of fps / camera rate). Every frame must verify (ok) or the run fails. Run it
on the laptop and on the Pi 5 (--label) to get both rows; --threads N repeats verify + decode in N worker
processes for the multi-core number.
Writes sim_out/receiver_capacity/<label>.json and .md.
"""
import argparse
import json
import os
import platform
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "software")]
from link import fastrx                    # noqa: E402
from link.sources import open_source       # noqa: E402
from model import hw                       # noqa: E402

KEY = bytes(range(16))
SID = 0x5EC0_CAFE_0001
OUT = ROOT / "sim_out" / "receiver_capacity"


def make_frames(size, mode, n, source, quality):
    """n contract-v3 JPEGs as the board sends them (E5 shuffled), C encoder if there is one."""
    w, h = size
    src = open_source(source, w, h, loop=True)
    imgs = [src.read() for _ in range(n)]
    try:
        from system.arm.sw_encoder import SoftwareBackend, available
        from system.board.pynq_driver import SecureJpegIP
        if not available():
            raise ImportError
        ip = SecureJpegIP(SoftwareBackend(contract=3, threads=1, e5=True))
        ip.setup_session(KEY, SID, quality)
        out = []
        for i, rgb in enumerate(imgs):
            scan, tag = ip.encode(rgb, mode, i + 1)
            out.append(ip.build_jpeg(w, h, mode, i + 1, scan, tag))
        return out, "C encoder"
    except ImportError:
        out = []
        for i, rgb in enumerate(imgs):
            j = hw.encode_frame_v3(rgb, quality, mode, KEY, i + 1, SID)["jpeg"]
            out.append(hw.arm_shuffle(j, KEY, SID, i + 1) if mode == hw.MODE_E5 else j)
        return out, "golden model"


def time_frames(jpegs, reps=1):
    import cv2
    tv, td = [], []
    for _ in range(reps):
        for j in jpegs:
            t0 = time.perf_counter()
            r = fastrx.receive_frame(j, KEY)
            t1 = time.perf_counter()
            if not r.ok:
                raise RuntimeError(f"frame {r.frame_ctr} did not verify: {r.reason}")
            img = cv2.imdecode(np.frombuffer(r.plain_jpeg, np.uint8), cv2.IMREAD_COLOR)
            t2 = time.perf_counter()
            if img is None:
                raise RuntimeError("OpenCV could not decode the plain JPEG")
            tv.append(t1 - t0)
            td.append(t2 - t1)
    return tv, td


def _worker(args):
    jpegs, reps = args
    t0 = time.perf_counter()
    time_frames(jpegs, reps)
    return len(jpegs) * reps, time.perf_counter() - t0


def parallel_fps(jpegs, threads, reps):
    with ProcessPoolExecutor(threads) as ex:
        list(ex.map(_worker, [(jpegs[:1], 1)] * threads))      # start the workers (and build C) untimed
        t0 = time.perf_counter()
        res = list(ex.map(_worker, [(jpegs, reps)] * threads))
        dt = time.perf_counter() - t0
    return sum(n for n, _ in res) / dt


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sizes", nargs="+", default=["320x240", "640x480", "1280x720"])
    ap.add_argument("--modes", type=int, nargs="+", default=[2, 5])
    ap.add_argument("--frames", type=int, default=30)
    ap.add_argument("--reps", type=int, default=3, help="passes over the frames (timing)")
    ap.add_argument("--threads", type=int, default=0, help="also measure N worker processes (0 = skip)")
    ap.add_argument("--source", default="synthetic")
    ap.add_argument("--quality", type=int, default=75)
    ap.add_argument("--label", default=platform.node() or "host")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    rows = []
    native = fastrx.available()
    for s in a.sizes:
        w, h = map(int, s.lower().split("x"))
        for m in a.modes:
            jpegs, enc = make_frames((w, h), m, a.frames, a.source, a.quality)
            tv, td = time_frames(jpegs, a.reps)
            v_ms, d_ms = 1e3 * statistics.median(tv), 1e3 * statistics.median(td)
            fps_v, fps_vd = 1e3 / v_ms, 1e3 / (v_ms + d_ms)
            row = dict(size=s, mode=m, frames=len(jpegs), mean_bytes=int(statistics.mean(map(len, jpegs))),
                       verify_ms=round(v_ms, 3), decode_ms=round(d_ms, 3), fps_verify=round(fps_v, 1),
                       fps_verify_decode=round(fps_vd, 1), cameras_at_15fps=int(fps_vd // 15),
                       cameras_at_30fps=int(fps_vd // 30), encoder=enc)
            if a.threads > 1:
                row["threads"] = a.threads
                row["fps_parallel"] = round(parallel_fps(jpegs, a.threads, a.reps), 1)
            rows.append(row)
            print(f"{s} E{m}: verify {v_ms:.2f} ms, decode {d_ms:.2f} ms -> {fps_vd:.0f} fps, "
                  f"{row['cameras_at_15fps']} cameras at 15 fps", flush=True)
    meta = dict(label=a.label, machine=platform.machine(), processor=platform.processor(), cpus=os.cpu_count(),
                python=platform.python_version(), native_receiver=native, source=a.source, quality=a.quality)
    md = [f"# Receiver capacity on {a.label} (X34)", "",
          f"{meta['machine']}, {meta['cpus']} CPUs, C receiver: {native}. One core unless a parallel column is shown; "
          "median per frame.", "",
          "| Size | Mode | Bytes | Verify+decrypt (ms) | Decode (ms) | fps verify | fps verify+decode | Cameras at 15 / 30 fps"
          + (" | fps parallel |" if a.threads > 1 else " |"),
          "|---|---|---|---|---|---|---|---|" + ("---|" if a.threads > 1 else "")]
    for r in rows:
        md.append(f"| {r['size']} | E{r['mode']} | {r['mean_bytes']} | {r['verify_ms']} | {r['decode_ms']} "
                  f"| {r['fps_verify']} | {r['fps_verify_decode']} | {r['cameras_at_15fps']} / {r['cameras_at_30fps']} |"
                  + (f" {r.get('fps_parallel')} ({a.threads}) |" if a.threads > 1 else ""))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{a.label}.json").write_text(json.dumps(dict(meta=meta, rows=rows), indent=1))
    (out / f"{a.label}.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
