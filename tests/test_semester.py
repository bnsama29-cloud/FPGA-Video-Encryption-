"""4th-semester journal scripts (docs/JOURNAL_SEMESTER.md, X31-X36): each runs on tiny inputs and gives the
answer it must give. The board, the Pi 5 and the meter are replaced by the mock and synthetic logs."""
import ast
import csv
import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))

KEY = bytes(range(16))
SID = 0x5EC0_7E57_0001


def _frame(mode=2, ctr=1, w=32, h=32):
    from model import hw
    from model.testimage import make_image
    j = hw.encode_frame_v3(make_image(w, h), 75, mode, KEY, ctr, SID)["jpeg"]
    return hw.arm_shuffle(j, KEY, SID, ctr) if mode == hw.MODE_E5 else j


# ------------------------------------------------------------------ X36 time mark
def test_timemark_round_trip_keeps_the_frame_bytes():
    from link import timemark as tm
    from link.fastrx import receive_frame
    from model.container import parse_jpeg
    for mode in (2, 5):
        f = _frame(mode, ctr=7)
        m = tm.attach(f, KEY, 1_700_000_000_123_456, tm.CLOCK["ntp"], [(1, 42, 0, 15.0), (2, 3, 1, 0)])
        frame, payload = tm.split(m)
        assert frame == f, f"E{mode}: frame bytes changed by attach/split (first diff at " \
                           f"{next(i for i, (a, b) in enumerate(zip(frame, f)) if a != b)})"
        assert receive_frame(m, KEY).ok, f"E{mode}: the receiver must still accept the frame with the mark in it"
        ftag = parse_jpeg(f).secure()[4]
        d = tm.verify(payload, KEY, SID, 7, ftag)
        assert d is not None, f"E{mode}: honest mark rejected"
        got = tm.describe(d)
        assert got["capture_us"] == 1_700_000_000_123_456 and got["clock"] == "ntp"
        assert got["markers"][0] == dict(kind="operator", seq=0, value=42, time_us=1_700_000_000_123_456 - 15_000)
        assert tm.verify(payload, KEY, SID, 8, ftag) is None, "mark accepted on another frame counter"
        assert tm.verify(payload, bytes(16), SID, 7, ftag) is None, "mark accepted under another key"


def test_timemark_tamper_matrix_rejects_every_attack():
    import timemark_test as tt
    rows, _ = tt.tamper_matrix((32, 32), [2, 5], 3, "synthetic")
    bad = [r for r in rows if not r["ok"]]
    assert not bad, f"first failing attack: {bad[0]}"
    assert {r["attack"] for r in rows} == set(tt.ATTACKS)


def test_timemark_decodes_in_a_standard_viewer():
    import cv2
    import numpy as np
    from link import timemark as tm
    m = tm.attach(_frame(2), KEY, 1, 0, [(5, 1, 0, 0)] * 8)
    img = cv2.imdecode(np.frombuffer(m, np.uint8), cv2.IMREAD_COLOR)
    assert img is not None and img.shape == (32, 32, 3)
    with pytest.raises(ValueError):
        tm.attach(_frame(2), KEY, 1, 0, [(1, 1)] * 9)


def test_timeline_export_and_align(tmp_path):
    from link import timeline
    ev = tmp_path / "events.jsonl"
    rows = [dict(src="receiver", kind="frame", verdict="ok", ctr=c, capture_us=1_000_000 * c, t=c + 0.05,
                 capture_latency_ms=50.0, mode="E2", clock="ntp", epoch=0) for c in range(1, 6)]
    rows.append(dict(src="receiver", kind="marker", ctr=3, capture_us=3_000_000, marker="sensor", value=7, seq=0,
                     time_us=2_990_000, t=3.06))
    ev.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    other = tmp_path / "pir.csv"
    other.write_text("unix_s,motion\n2.98,1\n9.0,0\n")
    assert timeline.main([str(ev), "--align", str(other), "--tolerance-ms", "50"]) == 0
    tl = list(csv.DictReader(open(tmp_path / "timeline.csv")))
    mk = list(csv.DictReader(open(tmp_path / "markers.csv")))
    al = list(csv.DictReader(open(tmp_path / "pir_aligned.csv")))
    assert len(tl) == 5 and mk[0]["kind"] == "sensor" and mk[0]["time_us"] == "2990000"
    assert al[0]["frame_ctr"] == "3" and al[1]["frame_ctr"] == "", f"alignment wrong: {al}"


# ------------------------------------------------------------------ X31 E5 order
def test_e5_order_stats_small(tmp_path):
    import e5_order_stats as eo
    assert eo.main(["--sizes", "64x48", "--frames", "60", "--out", str(tmp_path)]) == 0
    r = json.loads((tmp_path / "e5_order_stats.json").read_text())["rows"][0]
    assert r["segments"] == 12 and abs(r["permutation_bits"] - math.log2(math.factorial(12))) < 0.1
    assert 0.3 < r["fixed_points_mean"] < 2.0, f"fixed points per frame {r['fixed_points_mean']} (random: 1)"


# ------------------------------------------------------------------ X32 side channel
def test_welch_t():
    import side_channel as sc
    assert sc.welch([1, 1, 1], [1, 1, 1]) == 0.0
    assert math.isinf(sc.welch([1, 1, 1], [2, 2, 2]))
    t = sc.welch([1, 2, 3, 4], [11, 12, 13, 14])
    assert t < -4.5, f"t = {t}"


def test_side_channel_mock_capture(tmp_path):
    import side_channel as sc
    from system.board import side_channel_capture as cap
    assert cap.main(["--mock-lanes", "2", "--size", "32x32", "--frames", "8", "--out", str(tmp_path)]) == 0
    rows = sc.load(tmp_path / "capture.csv")
    assert len(rows) == 24 and {r["test"] for r in rows} == {"key", "content", "mode"}
    assert len({r["frame_ctr"] for r in rows}) == 24, "a frame counter (nonce) was reused"
    res = {(r["test"], r["measure"]): r for r in sc.analyse(rows)}
    k = res[("key", "scan_bytes")]
    assert k["mean_fixed"] == k["mean_random"] and not k["leaks"], f"the key changed the output size: {k}"


# ------------------------------------------------------------------ X33-X35
def test_network_sweep_scenario():
    import network_sweep as ns
    sc = ns.make_scenario(0.05, 20, 20, 0.0, 150)
    assert sc["steps"][0]["impair"] == dict(loss=0.05, delay_ms=20, jitter_ms=20, reorder=0.0)
    assert [s["attack"] for s in sc["steps"][1:]] == ns.ATTACKS
    assert all(s["at"] + s["duration"] < 150 for s in sc["steps"][1:])
    assert "impair" not in ns.make_scenario(0, 0, 0, 0, 150, impair=False)["steps"][0]
    assert ns.level_name(0.05, 20, 0, 0) == "loss0.05_jit20"


def test_soak_minute_rows_and_summary(tmp_path):
    import soak
    ev = [dict(src="receiver", kind="frame", verdict="ok", latency_ms=10 + i % 3, t=i) for i in range(50)]
    ev += [dict(src="receiver", kind="frame", verdict="tag-mismatch", t=20)]
    ev += [dict(src="sender", kind="window", mode="E2", threat=0.0, fps=10.0, epoch=1, temp_c=48.0,
                counts=dict(lost=1), t=i) for i in range(0, 50, 5)]
    r = soak.minute_row(1, 60.0, ev, lambda t: False, [])
    assert (r["ok"], r["rejected"], r["tag_mismatch"], r["lost"], r["windows"]) == (50, 1, 1, 10, 10)
    assert r["temp_c"] == 48.0 and r["fps_mean"] == 10.0 and r["false_alarm_windows"] == 0
    with open(tmp_path / "minutes.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=soak.COLS)
        w.writeheader()
        w.writerow(r)
        w.writerow(dict(r, minute=2, attack="bitflip", rejected=30))
    s = soak.summarise(tmp_path)
    assert s["minutes"] == 2 and s["rejected_in_calm_minutes"] == 1 and s["attack_minutes"] == 1


def test_receiver_capacity_tiny(tmp_path):
    import receiver_capacity as rc
    assert rc.main(["--sizes", "32x32", "--modes", "2", "5", "--frames", "2", "--reps", "1", "--label", "t",
                    "--out", str(tmp_path)]) == 0
    rows = json.loads((tmp_path / "t.json").read_text())["rows"]
    assert [r["mode"] for r in rows] == [2, 5] and all(r["fps_verify_decode"] > 0 for r in rows)


# ------------------------------------------------------------------ power, Pi 5, Kaggle, board listing
def test_meter_import_phases(tmp_path):
    from system.baselines import meter_import as mi
    phases = dict(idle=dict(start=100.0, end=160.0, fps=0.0), fpga=dict(start=180.0, end=240.0, fps=100.0))
    log = tmp_path / "log.csv"
    lines = ["Elapsed,Voltage(V),Current(A)"]
    for i in range(0, 1600):
        t = 90 + i * 0.1
        w = 3.0 if 180 <= t <= 240 else 2.0
        lines.append(f"{t - 90:.1f},5.0,{w / 5:.3f}")
    log.write_text("\n".join(lines))
    (tmp_path / "phases.json").write_text(json.dumps(dict(size="640x480", mode=2, phases=phases)))
    samples = mi.read_log(log, start=90.0)
    res = mi.per_phase(samples, phases, trim=5)
    assert res["idle"]["mean_w"] == pytest.approx(2.0) and res["fpga"]["mean_w"] == pytest.approx(3.0)
    assert res["fpga"]["mj_per_frame_above_idle"] == pytest.approx(10.0), res["fpga"]


def test_power_load_mock(tmp_path):
    from system.board import power_load
    assert power_load.main(["--mock", "--size", "32x32", "--seconds", "0.3", "--gap", "0", "--phases", "idle",
                            "fpga", "--out", str(tmp_path)]) == 0
    ph = json.loads((tmp_path / "phases.json").read_text())["phases"]
    assert ph["fpga"]["frames"] > 0 and ph["idle"]["end"] <= ph["fpga"]["start"]


def test_temperature_reader_is_safe():
    from link.sender import _safe, _temp_reader
    v = _safe(_temp_reader())
    assert v is None or -40 < v < 150


def test_kaggle_semester_jobs_parse():
    src = (ROOT / "software" / "system" / "kaggle" / "kaggle_runs.py").read_text()
    ast.parse(src)
    for job in ("semester_a", "semester_b", "semester_c"):
        assert job in src
    for script in ("e5_order_stats.py", "side_channel.py", "receiver_capacity.py", "network_sweep.py", "soak.py"):
        assert (ROOT / "experiments" / script).exists() and script in src, script


def test_pi5_scripts_are_valid_bash():
    import shutil
    import subprocess
    if not shutil.which("bash"):
        pytest.skip("no bash")
    for f in ("setup_pi5.sh", "netem.sh"):
        p = subprocess.run(["bash", "-n", str(ROOT / "software" / "system" / "pi5" / f)], capture_output=True, text=True)
        assert p.returncode == 0, f"{f}: {p.stderr}"


def test_pull_lists_side_channel_and_power_folders(tmp_path):
    from scripts import pull_board_results as pbr
    for d, name, body in (("side_channel", "capture_meta.json", '{"frames_per_test": 5}'),
                          ("power", "phases.json", "{}")):
        (tmp_path / "board" / d).mkdir(parents=True)
        (tmp_path / "board" / d / name).write_text(body)
    got = {n: s for n, s, _ in pbr.board_rows(tmp_path)}
    assert got == {"power": "done", "side_channel": "done"}, got


@pytest.mark.skipif(__import__("os").getenv("RUN_SLOW") != "1", reason="set RUN_SLOW=1 for the 70 s live run")
def test_timemark_live_link_delivers_every_marker():
    """sender.timemark + receiver.timemark=require on the live link: every frame carries a verified capture time,
    and every marker arrives once, including those raised while the bitflip attack corrupts every frame
    (they ride on later frames until the receiver's heartbeat acknowledges them)."""
    import timemark_test as tt
    L = tt.live(base_port=47560)
    assert L["frames_with_mark"] > 300 and L["frames"].get("ok") == L["frames_with_mark"]
    assert L["markers_sent"] >= 6 and not L["markers_lost"], L
    assert L["mitigated"] == "1/1" and L["false_alarm_windows"] == 0, L


def test_soak_late_frames_are_not_rejections(tmp_path):
    """Bug #95: the 6 h Kaggle soak (semester_b) reported 57 'rejected' frames in calm minutes; all 57 were 'late'
    (valid tag, overtaken by a newer frame through benign reordering), not tag failures or replays."""
    import soak
    ev = [dict(src="receiver", kind="frame", verdict="ok", latency_ms=10, t=i) for i in range(30)]
    ev += [dict(src="receiver", kind="frame", verdict="late", t=31), dict(src="receiver", kind="frame", verdict="late", t=32)]
    r = soak.minute_row(1, 60.0, ev, lambda t: False, [])
    with open(tmp_path / "minutes.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=soak.COLS)
        w.writeheader()
        w.writerow(r)
    s = soak.summarise(tmp_path)
    assert (s["rejected_in_calm_minutes"], s["late_in_calm_minutes"]) == (0, 2), \
        f"got rejected {s['rejected_in_calm_minutes']}, late {s['late_in_calm_minutes']}; expected 0 and 2"
