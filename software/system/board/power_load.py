"""Fixed workloads for measured power on the PYNQ-Z2 (journal plan X1, optional; needs a USB power meter).

On the laptop first (the meter's PC log and the board must share one clock): py software\\scripts\\set_board_clock.py
Then on the board, with the meter between the power supply and the board's USB power input:
    sudo -E python3 -m system.board.power_load --bitfile software/system/board/overlay/secure_jpeg_lanes.bit \
        --size 640x480 --mode 2 --seconds 60
Without a board (tests the script; the "fpga" phase uses the golden-model mock):
    python -m system.board.power_load --mock --size 64x48 --seconds 2 --gap 1

The board's power alone says little; what matters is the energy one frame costs ABOVE idle, on the FPGA and on
the ARM, for the same frames. This runs three phases one after another, --seconds each, with --gap seconds of
idle between them so the meter trace shows clear steps:
    idle   nothing runs (the board booted, overlay loaded)
    fpga   the FPGA encodes frames in a loop (ip.encode + headers on the ARM, as first_contact's full frame)
    cpu    the C encoder on both A9 cores encodes the same frames (software/system/arm/sw_encoder.py)
It writes the start and end time of every phase (board clock, Unix seconds) and the frames per second reached.
software/system/baselines/meter_import.py then cuts the meter log at those times and gives watts per phase and
millijoules per frame above idle. The board clock must match the PC that logs the meter (set_board_clock.py
right before; the import also takes --offset).
Writes sim_out/board/power/phases.json (pulled to the laptop by pull_board_results.py).
"""
import argparse
import json
import time
from pathlib import Path

from link.sources import open_source
from system.board.pynq_driver import MockBackend, SecureJpegIP

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "sim_out" / "board" / "power"           # pull_board_results.py copies sim_out/board
KEY = bytes(range(16))
SID = 0x5EC0_90E2_0001


def loop(ip, imgs, mode, seconds):
    w, h = imgs[0].shape[1], imgs[0].shape[0]
    n, t0 = 0, time.time()
    while time.time() - t0 < seconds:
        rgb = imgs[n % len(imgs)]
        scan, tag = ip.encode(rgb, mode, n + 1)
        ip.build_jpeg(w, h, mode, n + 1, scan, tag)
        n += 1
    t1 = time.time()
    return dict(start=t0, end=t1, frames=n, fps=round(n / (t1 - t0), 2))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bitfile", default=str(ROOT / "software" / "system" / "board" / "overlay" /
                                             "secure_jpeg_lanes.bit"))
    ap.add_argument("--mock", action="store_true", help="golden-model mock instead of the FPGA")
    ap.add_argument("--size", default="640x480")
    ap.add_argument("--mode", type=int, default=2)
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--gap", type=float, default=20.0)
    ap.add_argument("--phases", nargs="+", default=["idle", "fpga", "cpu"], choices=["idle", "fpga", "cpu"])
    ap.add_argument("--cpu-threads", type=int, default=2)
    ap.add_argument("--source", default="synthetic")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    w, h = map(int, a.size.lower().split("x"))
    src = open_source(a.source, w, h, loop=True)
    imgs = [src.read() for _ in range(16)]
    res = dict(experiment="X1 measured power", size=a.size, mode=a.mode, seconds=a.seconds, gap=a.gap,
               mock=a.mock, phases={})
    for k, ph in enumerate(a.phases):
        if k:
            print(f"gap {a.gap:g} s ...", flush=True)
            time.sleep(a.gap)
        print(f"phase {ph}: {a.seconds:g} s", flush=True)
        if ph == "idle":
            t0 = time.time()
            time.sleep(a.seconds)
            res["phases"][ph] = dict(start=t0, end=time.time(), frames=0, fps=0.0)
            continue
        if ph == "fpga":
            if a.mock:
                backend = MockBackend(contract=3, lanes=2, e5=True)
            else:
                from system.board.pynq_driver import PynqBackend
                backend = PynqBackend(a.bitfile, max_pixels=w * h)
        else:
            from system.arm.sw_encoder import SoftwareBackend
            backend = SoftwareBackend(contract=3, threads=a.cpu_threads, e5=True)
        ip = SecureJpegIP(backend)
        ip.setup_session(KEY, SID, 75)
        res["phases"][ph] = r = loop(ip, imgs, a.mode, a.seconds)
        print(f"  {r['frames']} frames, {r['fps']} fps", flush=True)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "phases.json").write_text(json.dumps(res, indent=1))
    print(f"-> {out / 'phases.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
