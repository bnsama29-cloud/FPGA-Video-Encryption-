"""software/scripts/events_to_raw.py: DVS Gesture samples (Tonic layout, in a .tar.gz or a folder) -> EVT 2.0 RAW
that nv_replay --file reads back event for event (no network: a stand-in archive is written to tmp_path)."""
import subprocess
import sys
import tarfile
from pathlib import Path

import numpy as np

from neuro import evt2

ROOT = Path(__file__).resolve().parents[1]


def _fake_archive(tmp_path):
    d = tmp_path / "ibmGestureTest" / "user24_fluorescent_led"
    d.mkdir(parents=True)
    rng = np.random.default_rng(3)
    for g in (1, 0):                                  # written out of order: the script sorts by gesture
        n = 3000
        t = np.sort(rng.uniform(20.0, 400.0, n))     # ms, as in Tonic's files
        np.save(d / f"{g}.npy", np.stack([rng.integers(0, 128, n), rng.integers(0, 128, n),
                                          rng.integers(0, 2, n), t], 1))
    tgz = tmp_path / "ibmGestureTest.tar.gz"
    with tarfile.open(tgz, "w:gz") as tf:
        tf.add(tmp_path / "ibmGestureTest", "ibmGestureTest")
    return tgz


def test_archive_and_folder_give_the_same_raw(tmp_path):
    tgz = _fake_archive(tmp_path)
    outs = []
    for src, name in ((tgz, "a.raw"), (tmp_path, "b.raw")):
        r = subprocess.run([sys.executable, str(ROOT / "software/scripts/events_to_raw.py"), "--dvsgesture", str(src),
                            "--seconds", "10", "--out", str(tmp_path / name)], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        outs.append((tmp_path / name).read_bytes())
    assert outs[0] == outs[1]
    words, geom = evt2.read_raw(tmp_path / "a.raw")
    assert (geom.W, geom.H) == (128, 128)
    cd, _ = evt2.decode(words)
    first = np.load(tmp_path / "ibmGestureTest/user24_fluorescent_led/0.npy")
    want_t = np.rint(np.sort(first[:, 3]) * 1000).astype(np.int64)
    got_t = np.asarray(cd["t"][:len(want_t)], dtype=np.int64)
    k = np.flatnonzero(got_t - got_t[0] != want_t - want_t[0])
    assert k.size == 0, f"first mismatch at event {k[0]}: got t {got_t[k[0]]}, expected {want_t[k[0]]}"
    assert len(cd) == 6000
