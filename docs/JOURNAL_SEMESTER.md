# Journal, 4th semester: what to run, where, and who runs it

Follow-up to `JOURNAL_RUNBOOK.md` (X1-X30, run in November). This adds the experiments X31-X36 from the
semester roadmap, the Raspberry Pi 5 roles, three Kaggle jobs that run in parallel on three accounts, and the
optional power meter. Nothing here needs new hardware except the optional USB meter. Every number comes from a
script that writes it to `sim_out/`; results go into `results/` only as copies of those files.

| # | Experiment | Question a reviewer asks | Where | Script |
|---|---|---|---|---|
| X31 | E5 order statistics | is the keyed segment order uniform and new in every frame? | Kaggle A (or laptop) | `experiments/e5_order_stats.py` |
| X32 | Side channel (timing and size, TVLA t-test) | does the key, the picture or the mode show in the fabric time or the size? | board (+ Kaggle A for the size part) | `system.board.side_channel_capture` + `experiments/side_channel.py` |
| X33 | Network sweep | does the defence tell an attack from a bad network? false alarms under loss and jitter | Kaggle B (simulation), board + Pi 5 (real) | `experiments/network_sweep.py` |
| X34 | Receiver capacity | how many cameras can one receiver verify and decode? | laptop, Pi 5, Kaggle A | `experiments/receiver_capacity.py` |
| X35 | 24 h soak | does it stay correct and fast for a day (counters, memory, heat, rekeys)? | board + laptop (+ Pi 5 time server); Kaggle B (simulation, 6 h) | `experiments/soak.py` |
| X36 | Authenticated capture time and event markers | can the time and events of a frame be trusted and lined up with other data? | laptop, board | `experiments/timemark_test.py`, `python -m link.timeline` |
| X1 | Measured power (optional, needs a USB meter) | energy per frame above idle, FPGA against ARM | board + meter | `system.board.power_load` + `system.baselines.meter_import` |
| Pi 5 | ARM baseline on a 2023 core, edge receiver, attacker machine, Wi-Fi AP | is the FPGA still worth it next to a modern ARM? attacks from a real third machine | Pi 5 | `software/system/pi5/README.md` |

**Who does what.** Samarth: the three Kaggle jobs (one per account, all at the same time, section 2). tom:
laptop, board and Pi 5 (sections 3-6). Order: merge this branch into `journal-version` first, because the Kaggle
jobs and the board clone it.

## 1. Get the branch (laptop, board, Pi 5)

```bat
cd D:\FPGA-journal
git fetch origin && git checkout journal-version && git pull
py -m pytest -q tests/test_semester.py
```

On the board, copy the repo to a fresh folder as on the 7 Nov board day (`docs/BOARD_JOURNAL.md` §1; use
`/home/xilinx/fpga_journal`, never the old `/home/xilinx/fpga`).

## 2. Kaggle (Samarth, three accounts in parallel)

Each account runs one job of `software/system/kaggle/kaggle_runs.py`. In every account:

1. New notebook. Settings: Internet ON (the account must be phone-verified). Account C: Accelerator = GPU T4.
2. Paste the whole `kaggle_runs.py` into one code cell. Change the line `JOB = "journal"` to the job below.
   Check `QUICK = False` in the `semester` block (set it to `True` once first for a 15-minute smoke test if you
   like; those numbers mean nothing).
3. Save Version, then "Save & Run All (Commit)". The browser can be closed.
4. When it finishes, open the version, Output tab, download `semester_<a|b|c>_results.zip`. The zip is rewritten
   after every step, so a crash still leaves what finished before it. `run_log.json` inside says which steps
   passed.

| Account | `JOB =` | Time | Runs |
|---|---|---|---|
| 1 | `"semester_a"` | ~3 h, CPU | X31 order statistics (4 sizes, 5000 frames); X32 size side channel on the emulated IP with Foreman; X34 receiver capacity on Kaggle's CPU; chosen-plaintext test on Foreman and Akiyo |
| 2 | `"semester_b"` | ~8-9 h, CPU | X33 network sweep (6 loss rates × 3 jitter levels, 5 attacks each); 1-8 cameras; video identification from frame sizes on 6 Xiph sequences with padding; X35 soak in simulation for up to 6 h |
| 3 | `"semester_c"` | ~5-7 h, GPU T4 | X18b stronger learned attacker: 320x240, and a PatchGAN (adversarial) variant, on E2, E4, E5 |

The jobs clone `journal-version` of tom's fork (`REPO_URL` in the block). If the clone says the branch has no
semester scripts, the merge is not done yet. Send the three zips to tom; they go into git as described in
section 7.

## 3. Laptop only (tom, no board)

```bat
py experiments\receiver_capacity.py --sizes 320x240 640x480 1280x720 1920x1088 --modes 0 2 5 --threads 4 --label laptop
py experiments\timemark_test.py --live
py -m link.timeline sim_out\runs\timemark\events.jsonl
```

`timemark_test.py` prints the tamper matrix (every attack on the mark must be rejected), the cost per frame and,
with `--live`, a 70 s link run where every marker (operator, sensor, rekey, mode change, alarm) must arrive once
with its own time, also those raised while the attack corrupts every frame. `link.timeline --align other.csv
--time-col unix_s` joins any other time series (a sensor log, the Pi's temperature) to the video by capture time.

## 4. Board day (tom; same start-up as `docs/BOARD_JOURNAL.md` §2-3)

Start as always: board powered, cable, `py software\scripts\set_board_clock.py`, then the bit-exact gate
`first_contact` (BOARD_JOURNAL §4.1). Nothing below counts unless the gate passed on the same image.

**X32 side channel (~5 min per size), on the board:**
```bash
cd /home/xilinx/fpga_journal
sudo -E env PYTHONPATH=software python3 -m system.board.side_channel_capture \
    --bitfile software/system/board/overlay/secure_jpeg_lanes4.bit --size 320x240 --frames 5000
sudo -E env PYTHONPATH=software python3 -m system.board.side_channel_capture \
    --bitfile software/system/board/overlay/secure_jpeg_lanes4.bit --size 640x480 --frames 3000 \
    --out sim_out/board/side_channel_640
```
On the laptop: `py software\scripts\pull_board_results.py`, then
`py experiments\side_channel.py` and `py experiments\side_channel.py --csv sim_out\board\side_channel_640\capture.csv --out sim_out\board\side_channel_640`.
Expected: the key test shows no |t| above 4.5 in cycles, in_wait, out_stall or size; content separates in size
(by design) and the table says whether the cycles do; the mode test shows the cost of encryption in cycles.

**X36 time marks from the board (~2 min):** `py experiments\timemark_test.py --external-sender 192.168.2.99`;
start the board command it prints (it contains `--set sender.timemark=true`).

**X33 network sweep with the board (~25 min):** `py experiments\network_sweep.py --external-sender 192.168.2.99`.
Before each of the 8 levels it prints a NEW board command: Ctrl+C the old one on the board, start the new one.

**X35 24 h soak:** laptop on mains power, sleep and Windows Update paused, then
```bat
py experiments\soak.py --hours 24 --external-sender 192.168.2.99 --rekey-min 10 --attack-every 30
```
start the board command it prints and leave both running. One row per minute is written to
`sim_out\runs\board_soak\minutes.csv` as it goes; if anything stops, `py experiments\soak.py --summarise
sim_out\runs\board_soak` still gives the table. Board clock: use the Pi 5 as time server
(`software/system/pi5/README.md` §3), or re-run `set_board_clock.py` every few hours and note when.

**X1 power (only with a USB meter, ~4 min):** meter between the supply and the board, meter logging on the
laptop, `set_board_clock.py`, then on the board
`sudo -E env PYTHONPATH=software python3 -m system.board.power_load --bitfile software/system/board/overlay/secure_jpeg_lanes4.bit --size 640x480 --mode 2`.
On the laptop after pulling: `py -m system.baselines.meter_import <meter export>.csv --phases sim_out\board\power\phases.json`.

## 5. Raspberry Pi 5 (tom)

Set-up, wiring, routes and the time server: `software/system/pi5/README.md`. Then:

```bash
# on the Pi
python -m system.arm.arm_baseline --sizes 320x240 640x480 1280x720 --threads 1 2 4 --out sim_out/pi5
python experiments/receiver_capacity.py --sizes 320x240 640x480 1280x720 --modes 2 5 --threads 4 --label pi5
```
```bat
:: on the laptop, the Pi as the attacker between the board and the laptop
py experiments\repeat_runs.py --reps 5 --external-sender 192.168.2.99 --attacker 10.42.0.1
py experiments\network_sweep.py --external-sender 192.168.2.99 --attacker 10.42.0.1 --netem-label wifi_5ghz --loss 0 --jitter 0
```
For a netem level: `sudo bash software/system/pi5/netem.sh wlan0 set "loss 5% delay 20ms 10ms"` on the Pi, run
the line above with `--netem-label netem_loss5_jit10`, then `netem.sh wlan0 clear`.

## 6. What each result is for in the paper

| Result | Claim it supports |
|---|---|
| X31 table | the E5 order behaves like a uniform random permutation per frame (log2(n!) bits; key and frame sensitivity) |
| X32 key test | no key-dependent timing or size in the fabric (constant-time claim, measured on silicon) |
| X32 content/mode | what an observer timing the board learns; why `link.pad` is needed for size |
| X33 | false alarms stay at 0 under realistic loss and jitter; reaction time per level |
| X34 laptop / Pi 5 / Kaggle | cameras per receiver; the Pi 5 as a low-cost edge receiver |
| X35 | 24 h without a rejected frame outside attacks, flat memory and fps, temperature curve |
| X36 | per-frame tamper-evident capture time and events at 35 + 8n bytes (n markers), a feature SRTP/RTCP and C2PA do not give per live frame |
| Pi 5 ARM baseline | FPGA against a 2023 ARM core, not only the 2012 A9 |
| X18b | the stronger (GAN, 320x240) attacker still fails on E5 |

## 7. Saving the results to git

Board day: `py software\scripts\pull_board_results.py`, then `py software\scripts\save_board_day.py --name
journal_<date>` copies `sim_out/board/*` (first_contact, side_channel, power) and `sim_out/runs/board_*`
(network sweep, soak, time marks) into `results/board/journal_<date>/` with a MANIFEST. Kaggle zips: unzip each
into `results/simulation/semester_kaggle/<a|b|c>/` unchanged and add one line per folder to that folder's README
(which job, which account, date). Pi 5: copy `sim_out/pi5/` and `sim_out/receiver_capacity/pi5.*` into
`results/board/pi5_<date>/`. Commit on `journal-version`.

## 8. Next (not in this branch yet)

Fabric changes for the journal, as one contract update with RTL, golden model and testbenches: (1) E5 order
computed in the fabric, with a segment offset table so the ARM sends segments by scatter-gather without
copying; (2) a fault check before the tag (plan H); (3) the capture time inside the fabric's authenticated
metadata (the ARM-side mark of X36 then becomes the fallback). Stretch: two-tier viewing keys (a guard key that
opens a coarse view, the full key for the authorized viewer).
