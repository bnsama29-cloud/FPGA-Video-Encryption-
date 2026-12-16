# N10b_board_d6c6f1f

Second paper-2 board run (N10b) on the PYNQ-Z2, 16 Dec 2026 (evening), tom's laptop and board (direct cable,
192.168.2.99). Same image as `N10_board_211ee94` (`software/system/board/overlay/neuro/nv.bit`, VERSION 4e560151,
U = 2, PAD built, FCLK0 read back at 100 MHz). Board code at commit d6c6f1f (bug #94: one push per recording and a
receive ring in `PynqBackend`), from `/home/xilinx/fpga_neuro/software`.

Real recording: one session of the DVS Gesture test archive (`ibmGestureTest.tar.gz`, first session found),
converted on the laptop with

    py software\scripts\events_to_raw.py --dvsgesture "%USERPROFILE%\Downloads\ibmGestureTest.tar.gz" --seconds 1 --out recordings\dvsgesture_1s.raw

(gestures joined with 100 ms gaps, first 1 s kept, EVT 2.0 with T = 1024 µs, 128 x 128). Board commands:

    sudo -E python3 -m system.board.neuro.nv_first_contact
    for L in 0 1 2 3 4; do sudo -E python3 -m system.board.neuro.nv_replay --synthetic --max-rate --level $L; done
    sudo -E python3 -m system.board.neuro.nv_replay --synthetic --timed
    for L in 0 1 2 3 4; do sudo -E python3 -m system.board.neuro.nv_replay --file ../recordings/dvsgesture_1s.raw --max-rate --level $L; done
    sudo -E python3 -m system.board.neuro.nv_replay --file ../recordings/dvsgesture_1s.raw --timed

copied back with `software/scripts/pull_board_results.py --remote /home/xilinx/fpga_neuro`.

`sim_out/neuro/n10/first_contact.json` and `replay_*.json` are the board's files, copied unchanged.
`board_tables.{md,json}` were then written from them by `experiments/neuro_board_tables.py` at commit d6c6f1f.
Hashes: `MANIFEST.md`.

Result: first contact 7/7; all 12 replays bit-exact, including the real DVS Gesture second (31,978 words,
979 packets) at levels 0-4 and timed. End-to-end (synthetic, max-rate) rose from about 0.055 (N10) to
0.150-0.154 M words/s. The real recording reaches only 0.058-0.061 M words/s: its packets are small
(about 33 words) and the driver still arms one S2MM transfer per packet from Python, so the output side waits
for the ARM (OUT_STALL about 0.71 of CYCLES). In max-rate runs the "PL busy" column therefore includes these
output stalls and is not a fabric rate; quote the fabric rate from the timed runs (72.5 M words/s synthetic,
47.8 M words/s DVS Gesture, where the ARM keeps the output drained) or from N10. The lower DVS figure fits a fixed
per-packet cost of roughly 30 clocks (tag and table refresh) on top of about 1.1 clocks per word: an estimate
from these two points, not a separate measurement.
