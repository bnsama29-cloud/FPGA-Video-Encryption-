"""N12 order-free attacker (internal review R3): set_input must not depend on address values, and must report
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


def test_worker_pool_start_method_exists_on_this_platform():
    """Bug #87: neuro_reid.py / neuro_task_accuracy.py asked for forkserver, which Windows lacks."""
    import multiprocessing as mp
    import neuro_common as C
    got = C.mp_context().get_start_method()
    assert got in mp.get_all_start_methods(), f"start method {got}, platform offers {mp.get_all_start_methods()}"
    exp = "forkserver" if "forkserver" in mp.get_all_start_methods() else "spawn"
    assert got == exp, f"got {got}, expected {exp}"


def test_n6_windows_and_window_vote():
    import neuro_task_accuracy as N6
    ev = _ev([(t, 1, 1, 1) for t in range(0, 6_000_000, 1000)])
    w = N6.windows_of(ev, 4, 1_000_000)
    starts = [int(x["t"].min()) for x in w]
    # starts linspace(0, 4_999_001, 4) = 0, 1_666_333.7, 3_332_667.3, 4_999_001; first events at or after them:
    assert starts == [0, 1_667_000, 3_333_000, 5_000_000], f"window starts {starts}"
    assert all(len(x) == 1000 for x in w), [len(x) for x in w]
    short = N6.windows_of(ev[:10], 3, 1_000_000)
    assert [len(x) for x in short] == [10, 10, 10], "a short recording must give n_win copies of itself"


def test_dvs_config_is_the_selected_candidate():
    """CONFIG['dvsgesture'] must be the round-4 winner H_rn18_win8 (results/neuro/N6sel_dvs_r4_7047eb5)."""
    import json
    from pathlib import Path
    import neuro_task_accuracy as T
    sel = json.loads((Path(__file__).resolve().parents[1] / "results/neuro/N6sel_dvs_r4_7047eb5/sim_out/neuro/n6sel"
                      "/dvsgesture/selection.json").read_text())
    assert sel["chosen"] == "H_rn18_win8", f"selection chose {sel['chosen']}, expected H_rn18_win8"
    assert T.CONFIG["dvsgesture"] == T.CANDIDATES["H_rn18_win8"] == sel["candidates"]["H_rn18_win8"]["config"], \
        f"CONFIG {T.CONFIG['dvsgesture']} != selected {sel['candidates']['H_rn18_win8']['config']}"
