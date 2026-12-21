# Kaggle 4th-semester runs (X31-X35, X18b), 20-21 Dec 2026

Unchanged contents of the three zips written by `software/system/kaggle/kaggle_runs.py` (`QUICK = False`, branch
`journal-version` of the fork), one Kaggle account each, run in parallel by Samarth; every step passed
(`run_log.json` in each folder). Guide: `docs/JOURNAL_SEMESTER.md`.

| Folder | Job | Hardware, time | Contents |
|---|---|---|---|
| `a/` | `semester_a` | 4 CPU cores, 22 min | `semester/e5_order_stats/` (X31, 320x240 to 1920x1088, 5000 frames), `semester/side_channel_mock/` (X32 size part on the emulated IP, Foreman CIF, 400 frames per test; its wall times are the Python mock, not the board), `semester/receiver_capacity/kaggle_cpu.*` (X34), `chosen_plaintext/` (Foreman, Akiyo) |
| `b/` | `semester_b` | 4 CPU cores, 7.2 h | `semester/network_sweep/` (X33, 6 loss rates x 3 jitter levels, 5 attacks each), `semester/multi_camera/` (1-8 simulated cameras on one machine), `semester/video_fingerprint/` (6 Xiph sequences, padding schemes), `semester/soak_sim/` (X35, 6 h) |
| `c/` | `semester_c` | GPU T4, 1.8 h | `semester/learned_320/` (learned attacker at 320x240), `semester/learned_gan/` (with PatchGAN loss, 160x128); E2, E4, E5 |

One file was regenerated: `b/semester/soak_sim/summary.json` and `summary.md` come from
`python experiments/soak.py --summarise results/simulation/semester_kaggle/b/semester/soak_sim` after bug #95
(late frames were counted as rejections), from the unchanged `minutes.csv`. The summary Kaggle wrote is kept
as `summary_kaggle.json` / `summary_kaggle.md`.
