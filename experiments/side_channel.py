"""Side-channel analysis (journal experiment X32): does the key, the picture or the mode show in time or size?

    python experiments/side_channel.py                    # board traces in sim_out/board/side_channel/ (pulled)
    python experiments/side_channel.py --csv results/board/<day>/side_channel/capture.csv
    python experiments/side_channel.py --mock-run --frames 300 --out sim_out/side_channel_mock   # no board

Input: the CSV of software/system/board/side_channel_capture.py (three fixed-vs-random tests: key, content,
mode). For each test and each measure (scan bytes, fabric CYCLES, IN_WAIT, OUT_STALL, ARM wall time) it
computes Welch's t between the two classes. The usual TVLA threshold is |t| > 4.5 (Goodwill et al., NIST NIAT
2011; about 1e-5 false-alarm chance per test): above it, the measure separates the classes. Equal constant
values in both classes give t = 0 ("constant"). What to expect, and what the paper can say:
    key      expected: no measure above 4.5, i.e. the key does not show in time or size (length-preserving
             encryption, a fixed-latency Ascon core and no key-dependent branch in the RTL).
    content  scan bytes far above 4.5 by design (JPEG size follows the picture; link.pad hides it on the wire);
             the interesting number is whether fabric CYCLES also separate, and by how much.
    mode     encrypted bits replace bits of the same length (INTERFACES.md section 2), so the entropy-coded
             length is the same in E0 and E1-E4; only JPEG byte stuffing (0xFF -> 0xFF 0x00) depends on the
             encrypted bit values, so scan bytes differ by a few bytes per frame at most. A small t on size is
             expected from stuffing; a cycle difference is the cost of encryption and is visible to anyone
             timing the board. The key test sees the same stuffing noise in both classes (equal means).
The wall time on the ARM includes Linux noise; quote the fabric counters for the hardware claim.
--mock-run captures on the golden-model mock first (sizes and wall time only; cycles are blank there).
Writes side_channel.json and .md into --out (default: next to the board's capture).
"""
import argparse
import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "software")]
OUT = ROOT / "sim_out" / "board" / "side_channel"    # where pull_board_results.py puts the board's capture
MEASURES = ["scan_bytes", "cycles", "in_wait", "out_stall", "wall_us"]
THRESHOLD = 4.5


def welch(a, b):
    """Welch's t of two samples; 0.0 for two equal constants, inf for two different constants."""
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return None
    ma, mb = sum(a) / na, sum(b) / nb
    va = sum((x - ma) ** 2 for x in a) / (na - 1)
    vb = sum((x - mb) ** 2 for x in b) / (nb - 1)
    den = math.sqrt(va / na + vb / nb)
    if den == 0:
        return 0.0 if ma == mb else math.inf
    return (ma - mb) / den


def load(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def analyse(rows):
    out = []
    for test in sorted({r["test"] for r in rows}):
        sub = [r for r in rows if r["test"] == test]
        for m in MEASURES:
            vals = {c: [float(r[m]) for r in sub if r["cls"] == c and r.get(m) not in ("", None)]
                    for c in ("fixed", "random")}
            if not vals["fixed"] or not vals["random"]:
                continue
            t = welch(vals["fixed"], vals["random"])
            if t is None:
                continue
            mf = sum(vals["fixed"]) / len(vals["fixed"])
            mr = sum(vals["random"]) / len(vals["random"])
            const = min(vals["fixed"]) == max(vals["fixed"]) and min(vals["random"]) == max(vals["random"])
            out.append(dict(test=test, measure=m, n_fixed=len(vals["fixed"]), n_random=len(vals["random"]),
                            mean_fixed=round(mf, 2), mean_random=round(mr, 2),
                            t=None if math.isinf(t) else round(t, 2), constant=const,
                            leaks=bool(math.isinf(t) or abs(t) > THRESHOLD)))
    return out


def write(res, meta, out):
    md = ["# Side channel: fixed-vs-random Welch t (X32)", "",
          f"Source: {meta.get('source_csv')}; board: {meta.get('board')}; size {meta.get('size')}; "
          f"mode {meta.get('mode')}. |t| > {THRESHOLD} = the measure separates the two classes.", "",
          "| Test | Measure | n fixed / random | Mean fixed | Mean random | t | Separates? |",
          "|---|---|---|---|---|---|---|"]
    for r in res:
        t = "inf" if r["t"] is None else ("0 (constant)" if r["constant"] and r["t"] == 0 else r["t"])
        md.append(f"| {r['test']} | {r['measure']} | {r['n_fixed']} / {r['n_random']} | {r['mean_fixed']} "
                  f"| {r['mean_random']} | {t} | {'YES' if r['leaks'] else 'no'} |")
    out.mkdir(parents=True, exist_ok=True)
    (out / "side_channel.json").write_text(json.dumps(dict(meta=meta, threshold=THRESHOLD, rows=res), indent=1))
    (out / "side_channel.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", help="capture.csv from side_channel_capture (default: sim_out/side_channel/)")
    ap.add_argument("--mock-run", action="store_true", help="capture on the mock first")
    ap.add_argument("--frames", type=int, default=300, help="with --mock-run: frames per test")
    ap.add_argument("--size", default="64x48", help="with --mock-run")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    out = Path(a.out)
    if a.mock_run:
        from system.board import side_channel_capture as cap
        cap.main(["--mock-lanes", "2", "--mock-e5", "--frames", str(a.frames), "--size", a.size,
                  "--out", str(out)])
    path = Path(a.csv) if a.csv else out / "capture.csv"
    meta_path = path.with_name("capture_meta.json")
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    meta["source_csv"] = str(path)
    write(analyse(load(path)), meta, out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
