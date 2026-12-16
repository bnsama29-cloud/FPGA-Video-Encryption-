"""N4c pooled topology attack (internal review R2): pooling co-activation over packets must find the layout when a
seen address keeps its pixel (plain, one static table set) and must find nothing under V2's per-packet tables."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
import neuro_topology_pooled as P  # noqa: E402

DT = np.dtype([("t", np.int64), ("x", np.int64), ("y", np.int64), ("p", np.int64)])


def _pairs_packet(rng, t0, W, H, n=40):
    """Events in pairs of horizontal neighbours firing 2 µs apart, pairs 50 µs apart (one packet of 1024 µs)."""
    xs, ys, ts = [], [], []
    for i in range(n):
        x, y = int(rng.integers(0, W - 1)), int(rng.integers(0, H))
        xs += [x, x + 1]
        ys += [y, y]
        ts += [t0 + 50 * i, t0 + 50 * i + 2]
    e = np.zeros(len(xs), DT)
    e["t"], e["x"], e["y"] = ts, xs, ys
    return e


def test_score_counts_a_neighbour_link_and_its_chance():
    # true pixels (0,0),(1,0),(5,5) seen as addresses 10, 11, 12 on a 16-wide sensor; learned partner 10 -> 11
    true = np.zeros(3, DT)
    true["x"], true["y"] = [0, 1, 5], [0, 0, 5]
    seen = true.copy()
    seen["x"], seen["y"] = [10, 11, 12], [0, 0, 0]
    got = P.score(true, seen, {10: 11, 11: 12}, 16, min_addr=3)
    # 10 -> 11: (0,0)-(1,0) right; 11 -> 12: (1,0)-(5,5) wrong; chance: 1/2 for each of the two (one neighbour of 2)
    assert got == (0.5, 0.5, 2 / 3), f"got {got}, expected (0.5, 0.5, 0.667)"


def test_pooling_finds_static_layout_but_not_fresh_tables():
    rng = np.random.default_rng(1)
    W, H = 32, 24

    class G:
        pass
    geom = G()
    geom.W, geom.H = W, H
    # fixed set of 60 neighbour pairs, each fires in many packets: pooled counts must find them
    pairs = [(int(rng.integers(0, W - 1)), int(rng.integers(0, H))) for _ in range(60)]
    pk = []
    for p in range(80):
        e = np.zeros(2 * 30, DT)
        for i, j in enumerate(rng.choice(60, 30, replace=False)):
            x, y = pairs[j]
            e[2 * i] = (p * 4096 + 100 * i, x, y, 1)
            e[2 * i + 1] = (p * 4096 + 100 * i + 2, x + 1, y, 1)
        pk.append(e)
    static = P.feistel.make_tables(P.SK.perm, P.SID, 0, W, H)
    prec = {}
    for name in P.VIEWS:
        seen = [P.view(e, name, ctr, geom, rng, static) for ctr, e in enumerate(pk)]
        partner = P.learn_partners(seen[:60], W, 20, rng)
        r = [P.score(e, s, partner, W, 8) for e, s in zip(pk[60:], seen[60:])]
        r = [x for x in r if x]
        prec[name] = float(np.mean([x[0] for x in r])) if r else 0.0
    assert prec["plain"] > 0.9 and prec["static"] > 0.9, f"pooled attack must find a fixed layout: {prec}"
    assert prec["V2"] < 0.2 and prec["ideal"] < 0.2, f"fresh per-packet tables must defeat pooling: {prec}"


def test_quick_run_writes_all_views(tmp_path):
    p = subprocess.run([sys.executable, "experiments/neuro_topology_pooled.py", "--quick", "--out", str(tmp_path)],
                       cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-2000:]
    d = json.loads((tmp_path / "pooled.json").read_text())
    views = {r["view"] for r in d["results"]}
    assert views == set(P.VIEWS), views
    for r in d["results"]:
        for m in P.METRICS:
            assert len(r[m]) == 3, f"view {r['view']}: metric {m} is not (mean, lo, hi): {r[m]}"
