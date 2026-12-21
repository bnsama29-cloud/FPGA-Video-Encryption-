"""E5 permutation statistics (journal experiment X31): is the keyed segment order uniform and new in every frame?

    python experiments/e5_order_stats.py                                   # 320x240 and 640x480, 2000 frames
    python experiments/e5_order_stats.py --sizes 640x480 1920x1088 --frames 5000

E5 sends the restart segments (one per 16x16 block) in a keyed order drawn from Ascon under a separate
shuffle key and the frame nonce (software/model/hw.py :: e5_order). standard_metrics.py and
chosen_plaintext.py measure what the pictures leak; this script checks the order itself, for n segments and
many frame counters under one key:
  position uniformity   where segment 0 and segment n/2 land, in 20 equal position bins: chi-square against
                        uniform (19 degrees of freedom; p > 0.01 expected)
  fixed points          segments that keep their own position, per frame (a random permutation: mean 1)
  frame to frame        share of segments at the same position in consecutive frames (ideal 1/n) and the
                        correlation of consecutive orders (ideal mean 0; about 0.3 % of frames over 3/sqrt(n))
  key one bit apart     the same two measures between the orders of two keys one bit apart, same frame
  permutation space     log2(n!) bits
The C order (software/system/board/fast_e5.py) is used when a C compiler is there; it is checked against the
golden model on the first frame of each size, so both give the same numbers.
Writes sim_out/e5_order_stats/e5_order_stats.json and .md.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "software")]
from model import hw                                    # noqa: E402

KEY, SID = bytes(range(16)), 0x5EC0_0E50
BINS = 20


def order_fn():
    """(function(key, sid, ctr, n) -> order, name); the C order when it builds, else the golden model."""
    try:
        from system.board import fast_e5
        if fast_e5.native_available():
            return fast_e5.e5_order, "C (fast_e5)"
    except Exception:
        pass
    return hw.e5_order, "golden model"


def flip_bit(key, bit=0):
    b = bytearray(key)
    b[bit // 8] ^= 1 << (bit % 8)
    return bytes(b)


def chi2_p(stat, dof):
    """Upper-tail p-value of a chi-square statistic (scipy when present, else Wilson-Hilferty)."""
    try:
        from scipy.stats import chi2
        return float(chi2.sf(stat, dof))
    except Exception:
        z = ((stat / dof) ** (1 / 3) - (1 - 2 / (9 * dof))) / math.sqrt(2 / (9 * dof))
        return 0.5 * math.erfc(z / math.sqrt(2))


def uniformity(positions, n):
    """Chi-square of segment positions in BINS equal bins against uniform."""
    edges = np.linspace(0, n, BINS + 1)
    counts, _ = np.histogram(positions, bins=edges)
    expected = len(positions) * np.diff(edges) / n
    stat = float(((counts - expected) ** 2 / expected).sum())
    return dict(chi2=round(stat, 2), dof=BINS - 1, p=round(chi2_p(stat, BINS - 1), 4))


def inverse(order):
    """position of each segment: inv[seg] = p where order[p] = seg."""
    inv = np.empty(len(order), np.int64)
    inv[np.asarray(order)] = np.arange(len(order))
    return inv


def pair_stats(a, b):
    """same-position share and correlation of the positions of every segment under two orders."""
    pa, pb = inverse(a), inverse(b)
    return float(np.mean(pa == pb)), float(np.corrcoef(pa, pb)[0, 1])


def measure(w, h, frames, fn):
    n = (w // 16) * (h // 16)
    first = fn(KEY, SID, 0, n)
    if list(first) != list(hw.e5_order(KEY, SID, 0, n)):
        raise SystemExit(f"{w}x{h}: the C order differs from the golden model (software/model/hw.py :: e5_order)")
    pos0, posmid, fixed, same, corr, ksame, kcorr = [], [], [], [], [], [], []
    k2 = flip_bit(KEY, 0)
    prev = None
    for ctr in range(frames):
        o = list(first) if ctr == 0 else list(fn(KEY, SID, ctr, n))
        inv = inverse(o)
        pos0.append(int(inv[0]))
        posmid.append(int(inv[n // 2]))
        fixed.append(int(np.sum(inv == np.arange(n))))
        if prev is not None:
            s, c = pair_stats(prev, o)
            same.append(s)
            corr.append(c)
        if ctr < min(frames, 500):                     # key sensitivity on the first 500 frames
            s, c = pair_stats(o, fn(k2, SID, ctr, n))
            ksame.append(s)
            kcorr.append(c)
        prev = o
    return dict(size=f"{w}x{h}", segments=n, frames=frames,
                permutation_bits=round(math.lgamma(n + 1) / math.log(2), 1),
                uniform_seg0=uniformity(pos0, n), uniform_mid=uniformity(posmid, n),
                fixed_points_mean=round(float(np.mean(fixed)), 3),
                consecutive_same_share=round(float(np.mean(same)), 5), consecutive_same_ideal=round(1 / n, 5),
                consecutive_corr_mean=round(float(np.mean(corr)), 4),
                consecutive_corr_max_abs=round(float(np.max(np.abs(corr))), 4),
                corr_bound_3sigma=round(3 / math.sqrt(n), 4),
                corr_over_bound_share=round(float(np.mean(np.abs(corr) > 3 / math.sqrt(n))), 4),
                key_bit_same_share=round(float(np.mean(ksame)), 5),
                key_bit_corr_mean=round(float(np.mean(kcorr)), 4))


def write(rows, out, impl):
    md = ["# E5 segment order statistics (X31)", "",
          f"Order from: {impl}. One key, frame counters 0..N-1; key sensitivity over the first 500 frames.", "",
          "| Size | Segments | Permutation space (bits) | Frames | Seg. 0 uniform (chi2, p) | Seg. n/2 uniform (chi2, p) "
          "| Fixed points / frame | Same position, next frame (ideal) | Corr. next frame (mean, max abs, share over 3/sqrt(n)) "
          "| Key 1 bit apart: same position, corr. |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        u0, um = r["uniform_seg0"], r["uniform_mid"]
        md.append(f"| {r['size']} | {r['segments']} | {r['permutation_bits']} | {r['frames']} | {u0['chi2']}, {u0['p']} "
                  f"| {um['chi2']}, {um['p']} | {r['fixed_points_mean']} | {r['consecutive_same_share']} "
                  f"({r['consecutive_same_ideal']}) | {r['consecutive_corr_mean']}, {r['consecutive_corr_max_abs']}, "
                  f"{r['corr_over_bound_share']} | {r['key_bit_same_share']}, {r['key_bit_corr_mean']} |")
    md += ["", "A uniform keyed order gives p well above 0.01, about one fixed point per frame, a same-position share "
           "near 1/n, a mean correlation near 0 and about 0.3 % of frames over the 3/sqrt(n) bound (normal tail)."]
    out.mkdir(parents=True, exist_ok=True)
    (out / "e5_order_stats.json").write_text(json.dumps(dict(order=impl, rows=rows), indent=1))
    (out / "e5_order_stats.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sizes", nargs="+", default=["320x240", "640x480"])
    ap.add_argument("--frames", type=int, default=2000)
    ap.add_argument("--out", default=str(ROOT / "sim_out" / "e5_order_stats"))
    a = ap.parse_args(argv)
    fn, impl = order_fn()
    rows = []
    for s in a.sizes:
        w, h = (int(v) for v in s.split("x"))
        print(f"{s}: {a.frames} frames ...", flush=True)
        rows.append(measure(w, h, a.frames, fn))
    write(rows, Path(a.out), impl)
    return 0


if __name__ == "__main__":
    sys.exit(main())
