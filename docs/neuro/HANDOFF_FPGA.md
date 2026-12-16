# Handoff: finishing the FPGA part of paper 2 (15 Dec 2026)

This file is written for whoever continues the hardware work, and for their Claude Code session. It is self-contained:
read it, `CLAUDE.md` (project rules), `docs/neuro/README.md` and `docs/neuro/TCSVT_PLAN.md`, then start.

## Where everything is

| What | Branch | Path |
|---|---|---|
| Code, RTL, tests, experiment results, board driver, built bitstream | `claude/project-thread-6jz8l7` (PR 71) | whole repo |
| Board image (no Vivado needed) | same | `software/system/board/overlay/neuro/` (`nv.bit`, `nv.hwh`, `MANIFEST.md`) |
| Paper draft (LaTeX, IEEE TCSVT) | `paper2-tcsvt` | `docs/paper2_tcsvt/` (`README.md`, `PLAN.md`) |

Not in git, on purpose (the repository is public): the datasets (Kaggle datasets `samarthium/neuro-inputs`,
`samarthhhhium/ibm-dvs-gesture`), the reference PDFs (copyrighted), Kaggle tokens, conference receipts.

## Setup on a new PC (Windows, PowerShell)

Pick a folder with no spaces in its path; below it is called `<ROOT>` (e.g. `D:\fpga`).

```powershell
cd <ROOT>
git clone https://github.com/bnsama29-cloud/FPGA-Video-Encryption-.git repo
cd repo
git checkout claude/project-thread-6jz8l7
git worktree add ..\paper paper2-tcsvt        # the paper, in <ROOT>\paper
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
python -m pytest tests -q -x                  # quick check; `make test` is the full regression (Git Bash)
python -m system.board.neuro.nv_first_contact --mock     # from software\ : golden-model dry run, expect PASS
```

Vivado 2026.1 (only for rebuilding or the area tables): call `<VIVADO>\settings64.bat` first, e.g.
`E:\FPGA\2026.1\Vivado\settings64.bat` on the original PC.

## What is left on the FPGA side

1. **Board run N10 (required; fills the PENDING box in Section VIII of the paper).**
   1. PYNQ-Z2 on Ethernet (direct cable: board at 192.168.2.99), power on, wait for the LEDs.
   2. Copy the repo folder to the board as `/home/xilinx/fpga` (Samba share `\\192.168.2.99\xilinx`, user and
      password `xilinx`, or WinSCP). The bitstream is already in it.
   3. Board terminal (`http://192.168.2.99:9090` -> New -> Terminal, or `ssh xilinx@192.168.2.99`):
      ```
      cd /home/xilinx/fpga/software
      sudo -E python3 -m system.board.neuro.nv_first_contact      # VERSION, then PASS per case
      sudo -E python3 -m system.board.neuro.nv_replay --synthetic --max-rate               # level 3 (default)
      for L in 0 1 2 4; do sudo -E python3 -m system.board.neuro.nv_replay --synthetic --max-rate --level $L; done
      sudo -E python3 -m system.board.neuro.nv_replay --synthetic --timed
      ```
      Optional, a real recording: copy one RAW EVT 2.0 file to the board and run
      `--file rec.raw --max-rate` and `--file rec.raw --timed` (add `--udp <laptop-ip>:5600` for the UDP path).
      Each run writes `sim_out/neuro/n10/replay_<name>_<mode>_L<level>.json`; first contact writes `first_contact.json`.
      Any FAIL: stop, keep the printed first mismatch (case, word, got, expected), follow "When fixing a failure"
      in `CLAUDE.md`. Do not change the golden model to make the board pass.
   4. On the laptop, from the repo folder: `python software\scripts\pull_board_results.py` (copies
      `sim_out/neuro/n10` from the board, keeps a dated backup).
   5. `python experiments\neuro_board_tables.py --dir sim_out\neuro\n10` writes `board_tables.{json,md}`.
   6. Save it as a snapshot in `results/neuro/` (a folder `N10_board_<commit>` with a README naming the run, like
      the other folders there; never edit numbers by hand), add a row to `results/neuro/README.md`, commit, push.
   Expected time: about 20 min setup, 5 min first contact, 30-45 min replay.
2. **Vivado area tables (optional).** `results/neuro/N2_vivado_169f7e3` still matches the RTL. To regenerate:
   `python hardware\vivado\neuro\run_vivado_neuro.py --steps ooc usweep blocks parse --jobs 1 --resume`
   (about 3-5 h, ~6 GB RAM per build; logs in `sim_build\vivado_neuro_logs\`, tables in `sim_out\neuro\n2\`).
3. **Measured TVLA on the board (optional, reviewer item R7 in `TCSVT_PLAN.md`).** Only if time allows.

## Then the paper (branch `paper2-tcsvt`, folder `<ROOT>\paper\docs\paper2_tcsvt`)

1. Copy or merge the new `results/neuro/N10_board_*` folder so `tools/make_numbers.py --res <ROOT>\repo\results\neuro`
   sees it; rerun `make_numbers.py` and `make_figures.py`.
2. Replace the `\pending{Board day ...}` box in Section VIII with the measured throughput, per-packet latency and
   the bit-exact result, using the generated numbers (`\n...` macros), not typed values.
3. Build (`latexmk -pdf main.tex`, or upload the folder to Overleaf), check the page count (target about 11 pages).
4. Commit on `paper2-tcsvt` with a clear message and push. Pull first: another session also edits this branch;
   merge, never force-push.

## Status of the experiments (all on Kaggle, saved in `results/neuro/`)

Done: N2 Vivado, N3-N6 (N6 DVS Gesture passes the gate, clean 97.3 %), N4b, N4c, N8, N9, N11-N18.
Still running when this was written: N12 order-free DVS Gesture, view V3 (Kaggle account samarthbnsul); Samarth
downloads and saves it.
