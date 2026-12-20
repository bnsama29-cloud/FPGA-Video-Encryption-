"""Timing and size traces for the side-channel test (journal experiment X32), on the PYNQ-Z2 or the mock.

On the board, from the board folder (same image as the journal board day):
    sudo -E python3 -m system.board.side_channel_capture \
        --bitfile software/system/board/overlay/secure_jpeg_lanes.bit --frames 2000
Without a board (only sizes and ARM wall time; the mock has no cycle counter):
    python -m system.board.side_channel_capture --mock-lanes 2 --mock-e5 --frames 100 --size 64x48

What it records. Three fixed-vs-random tests in the style of TVLA (Goodwill et al., NIST NIAT 2011): in each,
every frame is drawn at random (seeded) into a "fixed" or a "random" class, so slow drift of the board (heat,
other processes) falls on both classes alike:
    key      content fixed (frame 0 of --source); class fixed = one key, class random = a fresh random key
             per frame (setup_session each frame, also for the fixed class, so both pay the same). A leak here
             would mean the key changes the fabric's time or the output size.
    content  key fixed; class fixed = frame 0, class random = a random frame of --source. JPEG output size
             depends on the picture by design (that is what link.pad hides); this test says whether the
             fabric TIME also does, beyond the size.
    mode     key and content fixed; class fixed = E0 (no encryption), class random = --mode (default 2). Says
             whether switching encryption on is visible in time or size.
Every frame gets its own frame counter (a nonce is never reused). Per frame it writes: test, class, mode, scan
bytes, the fabric CYCLES / IN_WAIT / OUT_STALL counters (None on the mock or old images) and the ARM wall time
of ip.encode. The frames are not checked against the golden model here: run first_contact on the same image
first (bit-exact gate). experiments/side_channel.py turns the CSV into Welch t values.
Writes sim_out/board/side_channel/capture.csv and capture_meta.json; pull_board_results.py brings them to the
laptop and save_board_day.py into results/board/<day>/.
"""
import argparse
import csv
import json
import os
import random
import time
from pathlib import Path

from link.sources import open_source
from system.board.pynq_driver import MockBackend, SecureJpegIP

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "sim_out" / "board" / "side_channel"     # pull_board_results.py copies sim_out/board
SID = 0x5EC0_51DE_0001
FIELDS = ["test", "cls", "mode", "frame_ctr", "scan_bytes", "cycles", "in_wait", "out_stall", "wall_us"]


def capture(ip, size, frames_per_test, tests=("key", "content", "mode"), mode=2, source="synthetic",
            n_random=64, quality=75, seed=1):
    """Returns a list of rows (dicts with FIELDS). frames_per_test frames per test, classes drawn at random."""
    w, h = size
    src = open_source(source, w, h, loop=True)
    pool = [src.read() for _ in range(max(2, n_random))]
    fixed_img, fixed_key = pool[0], bytes(range(16))
    rng = random.Random(seed)
    rows, ctr = [], 1
    for test in tests:
        ip.setup_session(fixed_key, SID, quality)
        for _ in range(frames_per_test):
            cls = rng.choice(("fixed", "random"))
            key, img, m = fixed_key, fixed_img, mode
            if test == "key":
                if cls == "random":
                    key = bytes(rng.getrandbits(8) for _ in range(16))
                ip.setup_session(key, SID, quality)            # both classes pay the same register writes
            elif test == "content" and cls == "random":
                img = pool[rng.randrange(1, len(pool))]
            elif test == "mode" and cls == "fixed":
                m = 0
            t0 = time.perf_counter()
            scan, _tag = ip.encode(img, m, ctr)
            wall = time.perf_counter() - t0
            t = ip.last_timing
            rows.append(dict(test=test, cls=cls, mode=m, frame_ctr=ctr, scan_bytes=len(scan),
                             cycles=t.get("cycles"), in_wait=t.get("in_wait"), out_stall=t.get("out_stall"),
                             wall_us=round(wall * 1e6, 1)))
            ctr += 1
    return rows


def save(rows, meta, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "capture.csv", "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=FIELDS)
        wr.writeheader()
        for r in rows:
            wr.writerow({k: ("" if r[k] is None else r[k]) for k in FIELDS})
    (out / "capture_meta.json").write_text(json.dumps(meta, indent=1))
    print(f"{len(rows)} frames -> {out / 'capture.csv'}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bitfile", default=str(ROOT / "software" / "system" / "board" / "overlay" /
                                             "secure_jpeg_lanes.bit"))
    ap.add_argument("--mock-lanes", type=int, choices=[1, 2, 4], help="golden-model emulation, no board")
    ap.add_argument("--mock-e5", action="store_true")
    ap.add_argument("--size", default="320x240")
    ap.add_argument("--frames", type=int, default=2000, help="frames per test (default 2000)")
    ap.add_argument("--tests", nargs="+", default=["key", "content", "mode"], choices=["key", "content", "mode"])
    ap.add_argument("--mode", type=int, default=2, help="encrypted mode for the tests (default E2)")
    ap.add_argument("--source", default="synthetic")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--fclk", type=float, metavar="MHZ")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    w, h = map(int, a.size.lower().split("x"))
    if a.mock_lanes:
        backend = MockBackend(contract=3, lanes=a.mock_lanes, e5=a.mock_e5)
    else:
        from system.board.pynq_driver import PynqBackend
        backend = PynqBackend(a.bitfile, max_pixels=w * h, fclk_mhz=a.fclk)
    ip = SecureJpegIP(backend)
    t0 = time.time()
    rows = capture(ip, (w, h), a.frames, a.tests, a.mode, a.source, seed=a.seed)
    meta = dict(experiment="X32 side channel", board=not a.mock_lanes, bitfile=None if a.mock_lanes else
                os.path.basename(a.bitfile), contract=ip.contract, lanes=ip.lanes, size=a.size,
                frames_per_test=a.frames, tests=a.tests, mode=a.mode, source=a.source, seed=a.seed,
                fabric_hz=getattr(backend, "fabric_hz", None), seconds=round(time.time() - t0, 1),
                note="classes drawn at random per frame; analyse with experiments/side_channel.py")
    save(rows, meta, a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
