# N10_board_211ee94

First paper-2 board run (N10) on the PYNQ-Z2, 16 Dec 2026, tom's laptop and board (direct cable, 192.168.2.99).
Image: `software/system/board/overlay/neuro/nv.bit` (built 14 Dec from dc4acaa; VERSION 4e560151, U = 2, PAD built,
FCLK0 set to and read back at 100 MHz). Board code at commit 9b026fa (bugs #91-#93 fixed that day), from
`/home/xilinx/fpga_neuro/software`:

    sudo -E python3 -m system.board.neuro.nv_first_contact
    for L in 0 1 2 3 4; do sudo -E python3 -m system.board.neuro.nv_replay --synthetic --max-rate --level $L; done
    sudo -E python3 -m system.board.neuro.nv_replay --synthetic --timed

copied back with `software/scripts/pull_board_results.py --remote /home/xilinx/fpga_neuro`.

`sim_out/neuro/n10/first_contact.json` and `replay_*.json` are the board's files, copied unchanged.
`board_tables.{md,json}` were then written from them by `experiments/neuro_board_tables.py` at commit 211ee94
(adds the PL busy rate column). Hashes: `MANIFEST.md`.

Result: first contact 7/7 cases bit-exact; every replay (levels 0-4 max-rate, level 3 timed) bit-exact, 198 packets.
Fabric rate while it has input (PL busy): 72.5 (V3) to 84.8 (V0, V4) M words/s at 100 MHz. The end-to-end rate
(about 0.055 M words/s) is the Python driver on the ARM, which keeps the encryptor waiting 99.9 % of the time
(IN_WAIT); it is not a hardware limit.
