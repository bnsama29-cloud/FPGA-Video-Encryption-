# Selective encryption for video and event cameras on an FPGA SoC (PYNQ-Z2)

Samarth B N, Vijaysurya B S, Rishab H R, Aravind R, Suhas V J, Chethana Anand and Deepika Prabhakar, RV College
of Engineering, Bengaluru. This repository contains the hardware designs, the golden models they are verified
against, the attack experiments, the board software for the PYNQ-Z2 (Zynq-7020), and every measured result
together with the script that produced it.

It holds two designs that share one Ascon-AEAD128 core (NIST SP 800-232), key exchange and nonce layout:

| | Paper 1: frame video | Paper 2: event cameras |
|---|---|---|
| Input | RGB frames, MJPEG out | EVT 2.0 event words from a DVS sensor |
| What is encrypted | sign and amplitude bits of DCT coefficients inside the entropy coder (E0-E5) | polarity, addresses (keyed mixed-radix Feistel permutation) and timestamp bits per 1024 µs packet (V0-V4) |
| Output stays readable by standard tools | yes, every level is a valid JPEG | yes, V0-V3 stay EVT 2.0 |
| Authentication | 128-bit Ascon tag per frame, replay window | 128-bit Ascon tag per packet, replay window |
| Golden model | `software/model/` | `software/neuro/` |
| RTL | `hardware/rtl/` | `hardware/rtl/neuro/` |
| Design document | `docs/INTERFACES.md`, `docs/TESTING.md` | `docs/neuro/DESIGN.md` ([overview](docs/neuro/README.md)) |
| Results | `results/board`, `hardware`, `security`, `simulation` | `results/neuro/` |

Paper 1 is described first below; [Paper 2](#paper-2-event-camera-streams) follows.

# Paper 1: in-encoder selective encryption for MJPEG

## In one paragraph

A JPEG/MJPEG encoder for the Zynq-7020 FPGA SoC encrypts the sign and amplitude bits of selected DCT
coefficients **inside the entropy coder**, with a keystream from Ascon-AEAD128 (NIST SP 800-232). Huffman code
lengths never change, so every protection level is a valid JPEG that standard players and recorders accept;
only the key holder sees the picture. A 128-bit Ascon tag over the frame metadata and the coded scan rejects
modified, replayed and forged frames. The strongest level, E5, hides block positions with a keyed per-frame
permutation of restart segments that needs no frame buffer: the fabric codes and authenticates one segment
per macroblock, and the ARM core only reorders them. An authenticated feedback channel raises the protection
level when the receiver reports an attack.

```
            PYNQ-Z2 (Zynq-7020)
  ┌───────────────────────────────────────────────┐
  │ PL: colour 4:2:0, DCT, quantiser, zig-zag/RLE, │       UDP        ┌──────────────────────────────┐
  │     selective XOR, Huffman, Ascon keystream    │ ───────────────► │ receiver: replay window,     │
  │     + tag (1, 2 or 4 lanes)                    │   (attacker on   │ undo E5 order, verify tag,   │
  │ PS: headers, E5 order, key exchange + ratchet, │    the network)  │ decrypt, display             │
  │     adaptive policy                            │ ◄─────────────── │                              │
  └───────────────────────────────────────────────┘  authenticated   └──────────────────────────────┘
                                                      heartbeats, alerts
```

## Protection levels

| Level | Encrypted | Keystream bits |
|---|---|---|
| E0 | nothing (tag only) | 0 |
| E1 | AC sign bits | 1 per non-zero AC coefficient |
| E2 | + DC-difference sign bits (default) | |
| E3 | + AC amplitude bits | up to 11 per coefficient |
| E4 | + DC amplitude bits | |
| E5 | E4 + keyed per-frame permutation of all macroblocks (restart interval 1) | + the permutation |

Sign and amplitude encryption cannot hide which coefficients are non-zero, so E1–E4 leak an outline of the
scene; E5 removes it. `results/` holds the measurements of what each level leaks.

## Repository layout

Six folders; each has a README describing what is inside.

| Folder | Contents |
|---|---|
| `hardware/` | The encoder in Verilog-2001 (`rtl/`), cocotb testbenches bit-exact against the model (`tb/`), the Vivado 2026.1 flow (`vivado/`), the HLS DCT (`hls/`) and test vectors (`vectors/`). |
| `software/` | The golden model, the referee for every RTL block (`model/`); the system layer with sender, attacker channel, receiver, feedback, key exchange, policy and dashboard (`link/`); the PYNQ-Z2 board software, ARM baseline and attacks (`system/`); helper scripts (`scripts/`) and the default configuration (`configs/`). |
| `experiments/` | One script per result; each writes its numbers to `sim_out/`. |
| `results/` | Every measured result as the scripts wrote it: `board/`, `hardware/`, `security/`, `simulation/`. |
| `tests/` | Python tests: model, contract equivalence, system layer, experiments, result files. |
| `docs/` | Interface specification, verification method and bug log, benchmark method, research notes. |

The Python packages in `software/` keep their names (`model`, `link`, `system`): `pip install -r
requirements.txt` installs them in editable mode, `make` and `pytest` find them without that, and on the
board `export PYTHONPATH=$PWD/software` does the same.

## Requirements

* Python 3.10 or newer: `pip install -r requirements.txt` (GPU experiments: `requirements-gpu.txt`).
* For the RTL tests: Icarus Verilog 12.
* For the hardware build: Vivado 2026.1 (any recent version should work).
* For the board: a PYNQ-Z2 with the PYNQ 3.1.1 image.
* A C compiler (gcc) is optional; with it, the receiver and the ARM baseline use their C paths.

## Quick start (no hardware)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python software/scripts/check_setup.py          # one line per check, with the fix if something is missing
make test                              # golden model, system layer and every RTL block in Icarus
python -m link.run_all                 # the whole link with the attacker and the dashboard: http://localhost:8000
python software/scripts/emulated_board_check.py --quick   # every board program against an emulation of the bitstream
```

## Reproducing the results

Every number comes from a script that writes it to `sim_out/`; the snapshot of each finished run is in
`results/`, grouped into `board/`, `hardware/`, `security/` and `simulation/`, each folder with a README
saying which run produced it.
No number is typed by hand. `python -m system.figures.results_tables --root results` collects the tables
into one Markdown file; `tests/test_board_results.py` checks that every listed board file is present.

| Result | Script | Data in `results/` |
|---|---|---|
| Format compliance in four decoders | `software/system/figures/format_compliance.py` | `security/first_runs/` |
| Outline leakage per level, 95 % intervals | `experiments/measure_mode_tradeoff.py` | `security/final/`, `security/extra/` |
| Benchmark against four published schemes (SVE-Bench) | `experiments/benchmark_suite.py` (method: `docs/BENCHMARK_METHOD.md`) | `security/benchmark/` |
| Jigsaw solvers, chosen-plaintext attack | `software/system/attacks/jigsaw_attack.py`, `experiments/chosen_plaintext.py` | `security/final/`, `security/research/` |
| Sign-bit recovery (linear program), video identification from frame sizes | `experiments/sign_recovery.py`, `experiments/video_fingerprint.py` | `security/references/` |
| Trained U-Net attacker, person recognition | `experiments/learned_attack.py`, `experiments/recognition.py` | `security/final/`, `security/extra/` |
| Attack suite and benign impairments (system simulation) | `experiments/scenario.py` | `simulation/` |
| Cycles per pixel, lane throughput (RTL simulation) | `experiments/stall_profile.py`, `experiments/lanes_rtl_throughput.py` | `security/research/`, `hardware/lanes_rtl*/` |
| Post-route resources, timing, power | `hardware/vivado/run_vivado_day.py` | `hardware/vivado/` |
| Hardware figures of merit | `experiments/hw_efficiency.py` | `hardware/hw_efficiency/` |
| Board: bit-exact gate and timing; ARM baseline; energy | `software/system/board/first_contact.py`, `software/system/arm/arm_baseline.py`, `software/system/baselines/energy_table.py` | `board/` |
| Board as the sender: attack suite, fault injection after the tag | `experiments/scenario.py --external-sender`, `experiments/hw_tamper.py` | `board/board_day_24oct/runs/` |

The GPU and long-CPU experiments (learned attacker, benchmark, recognition) rerun in one cloud session with
`software/system/kaggle/kaggle_runs.py`.

## Hardware

**Verification.** The golden model is the referee: every RTL block has a cocotb testbench with random
back-pressure that reports the first mismatch, the encoders are byte-exact with the model in Icarus and in
Vivado XSim for one, two and four lanes and every level, and a test proves the model's frame-level and
stage-level views byte-identical. `docs/TESTING.md` describes the method and keeps a log of every defect
found, with its root cause and regression test.

**Build.** With Vivado on the PATH:

```bash
python hardware/vivado/run_vivado_day.py --steps xsim ooc lanes parse          # XSim + out-of-context place and route
python hardware/vivado/run_vivado_day.py --steps bd_lanes bd_lanes4 parse      # PYNQ-Z2 board images (.bit + .hwh)
```

The board images that produced `results/board/` are in `software/system/board/overlay/`; `MANIFEST.md` lists the SHA-256 of each,
and `python software/scripts/publish_bitstreams.py --check` verifies a copy.

**Board.** Copy the repository to the PYNQ-Z2 and run, as root in the PYNQ Python environment:

```bash
export PYTHONPATH=$PWD/software                                        # once per shell
python3 -m system.board.first_contact --bitfile software/system/board/overlay/secure_jpeg_lanes4.bit \
        --sizes 320x240 640x480 --frames 3 --timing-frames 50 --zero-copy      # bit-exact gate + timing
python3 -m system.board.board_sender --bitfile software/system/board/overlay/secure_jpeg_lanes.bit \
        --pq-kex --set link.host=<receiver IP> --set link.bind_host=0.0.0.0    # the board as the camera
```

and on the receiving machine `python -m link.run_all --no-sender --pq-kex --set link.sender_host=<board IP>`.
Every script has `--help`.

## Interfaces

`docs/INTERFACES.md` specifies the handshake convention, the AXI4-Lite register map, the nonce layout, the
tag, the keystream order and the JPEG container (contract v2 for the single pipeline, v3 for the lane
encoder).

## Data and privacy

The open sources (the Blender Foundation films and the Kodak images) can be downloaded and rerun. The four
private clips are copyrighted and are not distributed; they are identified by SHA-256 in
`software/system/clips_manifest.md`, and no frame of them is stored or shown. The key in `software/configs/default.toml` is a
public demo key; a deployment generates its own (`python software/scripts/demo_key.py`).

# Paper 2: event-camera streams

**What it does.** A sensor-side encryptor cuts an EVT 2.0 word stream into packets of 1024 µs, protects each
packet at one of five levels, and appends one Ascon-AEAD128 tag per packet. Levels V0-V3 leave the payload a
valid EVT 2.0 stream, so existing readers and tools still parse it; only the key holder sees the true pixel
addresses, polarities and fine timestamps.

| Level | Protects | Payload stays EVT 2.0 |
|---|---|---|
| V0 | nothing (tag only) | yes |
| V1 | polarity (keystream XOR) | yes |
| V2 | pixel addresses: keyed 8-round mixed-radix Feistel permutation of the W x H grid, new tables every packet | yes |
| V3 | V2 + polarity + low 6 timestamp bits; optional dummy-event padding | yes |
| V4 | full Ascon-AEAD128 encryption of the payload (baseline) | no |

**Hardware.** `nv_top` streams one event word per clock at 100 MHz on the Zynq-7020: packetizer, trailer and
padding, polarity masking, the Feistel stage (fixed latency, tables regenerated per packet into a second bank),
a FIFO, the Ascon tag unit (1, 2 or 4 rounds per clock) and an output mux, between an AXI DMA and DDR. The PS runs
the key exchange and the driver and writes keys and level over AXI-Lite. Block diagram and register map:
`docs/neuro/DESIGN.md`.

**Verification.** The model in `software/neuro/` is the referee. Every RTL block has a cocotb test, and
`hardware/tb/neuro/test_nv_top.py` checks the whole encryptor bit-exact against the model on every vector case
with random back-pressure. The board run (`results/neuro/N10_board_211ee94/`) checks the bitstream bit-exact
against the model on the PYNQ-Z2.

**Reproducing the results.** One script per experiment in `experiments/neuro_*.py` (table in
`experiments/README.md`); each writes `sim_out/neuro/<experiment>/`. The GPU runs go through
`software/system/kaggle/kaggle_neuro.py`. Every finished run is copied unchanged into `results/neuro/<run>/`;
`results/neuro/README.md` names the run and commit behind each folder.

| Result | Script | Folder in `results/neuro/` |
|---|---|---|
| Area, f_max, power (post-route, xc7z020-1) | `hardware/vivado/neuro/run_vivado_neuro.py`, `experiments/neuro_hw_tables.py` | `N2_vivado_*`, `N2_power_*`, `N2c_*` |
| Cycle walking vs mixed-radix Feistel | `experiments/neuro_walk_ablation.py` | `N2b_*`, `N2c_*` |
| Reconstruction attacks (E2VID, FireNet) | `experiments/neuro_recon_attack.py` | `B_N3_*` |
| Learned and topology attacks | `experiments/neuro_learned_attack.py`, `neuro_adjacency_attack.py`, `neuro_topology_pooled.py` | `N4_*`, `N4b_*`, `N4c_*` |
| Leakage of the public count series, padding | `experiments/neuro_leakage.py`, `neuro_mixing.py` | `N5_*`, `N13_*` |
| Task accuracy with and without the key | `experiments/neuro_task_accuracy.py`, `neuro_n6_select.py` | `N6_*`, `N6sel_*`, `N6x_*` |
| Permutation strength, reduced rounds, margin | `experiments/neuro_perm_strength.py`, `neuro_reduced_rounds.py`, `neuro_margin.py` | `N8_*`, `N14_*`, `N15_*` |
| Overhead, format-preserving vs V4 | `experiments/neuro_overhead.py`, `neuro_fpe_utility.py` | `N8_N9dvs_*`, `N11_*` |
| Person re-identification | `experiments/neuro_reid.py` | `N12_*`, `N12s_*`, `N12e_*`, `N12o_*` |
| Masked Ascon round (simulated TVLA, PROLEAD) | `experiments/neuro_tvla_sim.py`, `neuro_prolead.py` | `N16_*`, `N17_*` |
| Standard encryption metrics (NPCR, UACI, entropy, key sensitivity) | `experiments/neuro_standard_metrics.py` | `N18_*` |
| Board: bit-exact replay and throughput on the PYNQ-Z2 | `software/system/board/neuro/nv_first_contact.py`, `nv_replay.py`, `experiments/neuro_board_tables.py` | `N10_board_*` |

**Datasets.** N-MNIST, DVS Gesture and Event-ReId are public and are downloaded by
`software/scripts/get_events.py` (SHA-256 manifests); no recording is stored in this repository.
