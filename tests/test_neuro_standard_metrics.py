"""N18: experiments/neuro_standard_metrics.py (standard encryption metrics on the keyless count image)."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
import neuro_standard_metrics as N18  # noqa: E402


def test_flip_bit_changes_exactly_one_bit():
    m = bytes(16)
    for bit in (0, 7, 8, 127):
        d = np.unpackbits(np.frombuffer(N18.flip_bit(m, bit), np.uint8))
        assert d.sum() == 1, f"bit {bit}: {d.sum()} bits set, expected 1"


def test_npcr_uaci_known_values():
    a = np.zeros((2, 2), np.uint8)
    b = np.array([[0, 255], [0, 0]], np.uint8)
    assert N18.npcr_uaci(a, a) == (0.0, 0.0)
    npcr, uaci = N18.npcr_uaci(a, b)
    assert npcr == pytest.approx(0.25) and uaci == pytest.approx(0.25), (npcr, uaci)


def test_entropy_and_correlation_known_values():
    img = np.ones((4, 4))
    assert N18.address_entropy(img) == pytest.approx(4.0)       # 16 equal addresses
    ramp = np.tile(np.arange(8.0), (8, 1)) + np.arange(8.0)[:, None]
    c = N18.adjacent_corr(ramp)
    assert c["h"] == pytest.approx(1.0) and c["v"] == pytest.approx(1.0), c


def test_quick_run_expected_behaviour(tmp_path):
    d = N18.main(["--quick", "--out", str(tmp_path)])
    r = d["results"]
    # V1 masks only the polarity: addresses unchanged, a wrong key still recovers about half the events
    assert r["V1.xy_change"][0] == 0.0 and 0.4 < r["V1.p_change"][0] < 0.6, r["V1.p_change"]
    assert 0.4 < r["V1.wrong_key_exact"][0] < 0.6, r["V1.wrong_key_exact"]
    # V2/V3 move (almost) every address under a one-bit key change; a wrong key recovers (almost) nothing
    for lv in ("V2", "V3"):
        assert r[f"{lv}.xy_change"][0] > 0.95, (lv, r[f"{lv}.xy_change"])
        assert r[f"{lv}.wrong_key_exact"][0] < 0.01, (lv, r[f"{lv}.wrong_key_exact"])
    assert r["V3.ts_change"][0] > 0.9 and r["V2.ts_change"][0] == 0.0
    assert 0.45 < r["V4.ct_bit_change"][0] < 0.55 and r["V4.wrong_key_tag_ok"][0] == 0.0, r["V4.ct_bit_change"]
    assert (tmp_path / "standard_metrics.json").is_file() and (tmp_path / "standard_metrics.md").is_file()
