"""N12 order-free attacker (TCSVT review R3): set_input must not depend on address values, and must report
per-address counts, polarity and timing exactly. The network itself needs PyTorch (Kaggle / laptop)."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
import neuro_reid as R  # noqa: E402

DT = np.dtype([("t", np.int64), ("x", np.int64), ("y", np.int64), ("p", np.int64)])


def _ev(rows):
    e = np.zeros(len(rows), DT)
    for i, r in enumerate(rows):
        e[i] = r
    return e


def test_features_of_one_packet():
    # packet 0: address (5, 5) fires twice (ON at 100 µs, OFF at 612 µs), address (9, 1) once (ON at 356 µs)
    ev = _ev([(100, 5, 5, 1), (356, 9, 1, 1), (612, 5, 5, 0)])
    x = R.set_input(ev, 0, 1024, 0, kmax=4, pmax=2)
    exp0 = [1, np.log1p(2), 0.5, 100 / 1024, 612 / 1024, 512 / 1024, np.log1p(3)]
    exp1 = [1, np.log1p(1), 1.0, 356 / 1024, 356 / 1024, 0.0, np.log1p(3)]
    for k, exp in enumerate((exp0, exp1)):
        assert np.allclose(x[0, k], exp, atol=1e-6), f"packet 0 address {k}: got {x[0, k].tolist()}, expected {exp}"
    assert not x[0, 2:].any() and not x[1].any(), "slots without an address must stay zero"


def test_relabelling_inside_packets_changes_nothing():
    rng = np.random.default_rng(3)
    n = 2000
    ev = np.zeros(n, DT)
    ev["t"] = np.sort(rng.integers(0, 20_000, n))
    ev["x"], ev["y"], ev["p"] = rng.integers(0, 64, n), rng.integers(0, 48, n), rng.integers(0, 2, n)
    lab = ev.copy()
    for kk in np.unique(ev["t"] // 1024):                    # a fresh relabelling per packet, as V2 does
        m = ev["t"] // 1024 == kk
        perm = rng.permutation(64 * 48)
        q = perm[ev["y"][m] * 64 + ev["x"][m]]
        lab["x"][m], lab["y"][m] = q % 64, q // 64
    a, b = R.set_input(ev, 0, 20_000, 0), R.set_input(lab, 0, 20_000, 0)
    # rows equal as multisets (ties in (count, first) may swap slots)
    for p in range(a.shape[0]):
        sa = a[p][np.lexsort(a[p].T[::-1])]
        sb = b[p][np.lexsort(b[p].T[::-1])]
        assert np.array_equal(sa, sb), f"packet {p}: set features changed under relabelling"


def test_packet_cap_spreads_evenly():
    ev = _ev([(i * 1024 + 1, 0, 0, 1) for i in range(10)])
    x = R.set_input(ev, 0, 10 * 1024, 0, kmax=2, pmax=4)
    assert x[:, 0, 0].tolist() == [1, 1, 1, 1], f"got valid flags {x[:, 0, 0].tolist()}"


def test_network_is_order_free():
    torch = pytest.importorskip("torch")
    m = R.orderfree_net(torch, 5).eval()
    x = torch.rand(2, 6, 8, R.SET_F)
    x[..., 0] = (torch.rand(2, 6, 8) > 0.3).float()
    y = x[:, :, torch.randperm(8)]
    with torch.no_grad():
        d = (m.embed(x) - m.embed(y)).abs().max().item()
    assert d < 1e-5, f"embedding changed by {d} under a reordering of addresses"
