"""N4b attacker metrics (bug #85): chance level, neighbour availability, top-partner linker, ideal relabelling.

The adjacency attacker only sees which addresses fire when, so every score must be the same whatever the
addresses are called. These tests pin that, the chance levels and the ceiling on hand-made packets.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from neuro import attacks

ROOT = Path(__file__).resolve().parents[1]
DT = np.dtype([("t", np.int64), ("x", np.int64), ("y", np.int64), ("p", np.int64)])


def _sweep(n=12, y=3, step=10):
    """An edge sweeping right along one row: pixel x fires at t = x * step (two passes)."""
    t = np.concatenate([np.arange(n) * step, 500 + np.arange(n) * step])
    x = np.concatenate([np.arange(n), np.arange(n)])
    ev = np.zeros(len(t), DT)
    ev["t"], ev["x"], ev["y"] = t, x, y
    return ev


def _true_xy(ev, addr):
    key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(ev["x"], ev["y"]))}
    idx = [key[(int(a), int(b))] for a, b in addr]
    return np.stack([ev["x"][idx], ev["y"][idx]], 1)


def test_availability_ceiling():
    xy = np.array([[0, 0], [1, 0], [5, 5], [9, 9]])
    got = attacks.neighbour_availability(xy)
    assert got == 0.5, f"index 0: input {xy.tolist()}, got {got}, expected 0.5"
    assert attacks.neighbour_availability(np.zeros((0, 2), int)) == 0.0


def test_top_partner_finds_sweep_neighbours_and_chance():
    ev = _sweep()
    addr, r, c = attacks.coactivation_graph(ev, dt_us=10, k=1)
    xy = _true_xy(ev, addr)
    p, ch = attacks.top_partner_precision(xy, len(addr), r, c, rng=np.random.default_rng(0))
    assert p == 1.0, f"sweep: got precision {p}, expected 1.0 (each pixel's strongest partner is adjacent)"
    expected = (2 * 1 + 10 * 2) / 12 / 11      # end pixels have 1 neighbour, inner ones 2; n - 1 = 11
    assert abs(ch - expected) < 1e-12, f"chance: got {ch}, expected {expected}"


def test_scores_do_not_depend_on_labels():
    """A relabelling of the addresses (what V2 does inside one packet) leaves every attacker score unchanged."""
    ev = _sweep(n=20)
    rng = np.random.default_rng(1)
    perm = rng.permutation(64 * 64)
    lab = ev.copy()
    q = perm[ev["y"] * 64 + ev["x"]]
    lab["x"], lab["y"] = q % 64, q // 64
    out = []
    for seen in (ev, lab):
        addr, r, c = attacks.coactivation_graph(seen, dt_us=10, k=2)
        key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(seen["x"], seen["y"]))}
        idx = [key[(int(a), int(b))] for a, b in addr]
        xy = np.stack([ev["x"][idx], ev["y"][idx]], 1)
        _, emb = attacks.adjacency_embed(seen, dt_us=10, k=2)
        out.append((attacks.top_partner_precision(xy, len(addr), r, c)[0],
                    round(attacks.neighbour_recovery(xy, emb), 9), round(attacks.procrustes_error(xy, emb), 6)))
    assert out[0] == out[1], f"plain {out[0]} vs relabelled {out[1]}"


def test_quick_run_reports_chance_and_ideal_rows(tmp_path):
    p = subprocess.run([sys.executable, "experiments/neuro_adjacency_attack.py", "--quick", "--out", str(tmp_path)],
                       cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-2000:]
    d = json.loads((tmp_path / "adjacency.json").read_text())
    views = {r["view"] for r in d["results"]}
    assert {"plain", "V2", "ideal", "random"} <= views, views
    for r in d["results"]:
        for m in ("neighbour_recovery", "procrustes", "top_partner", "top_partner_chance", "availability"):
            assert m in r, f"view {r['view']}: metric {m} missing"
