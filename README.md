# Ascon-AEAD128 video encryption in programmable logic: MJPEG and event-camera streams

Samarth B N, Vijaysurya B S, Rishab H R, Aravind R, Suhas V J, Chethana Anand and Deepika Prabhakar,
Department of Electronics and Communication Engineering, RV College of Engineering, Bengaluru.

This repository holds two hardware designs for the PYNQ-Z2 (Zynq-7020) that share one Ascon-AEAD128 core
(NIST SP 800-232), key exchange and nonce layout. For each it contains the RTL, the Python golden model the RTL
is verified against bit for bit, the experiments, the board software, and every measured result together with
the script that produced it.

| Design | What it protects | Start here |
|---|---|---|
| **Playable but Private** (IEEE ICCE 2027) | MJPEG video: selective encryption inside the JPEG entropy coder, output stays a valid JPEG | this page |
| **Event-camera encryptor** | Event-camera (DVS) streams: authenticated, format-preserving encryption of EVT 2.0, one event per clock | [Event-camera encryptor](#event-camera-encryptor) below and `docs/neuro/README.md` |

Manuscripts are not kept in this repository.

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

## Event-camera encryptor

A sensor-side encryptor for event-camera streams. It cuts an EVT 2.0 word stream into 1024 µs packets, protects
each packet at one of five levels and appends a 16-byte Ascon-AEAD128 tag per packet. At V1–V3 the payload stays a
valid EVT 2.0 stream with the original event count, so recorders and rate monitors without the key keep working.

| Level | Protects | Payload stays EVT 2.0 |
|---|---|---|
| V0 | nothing (tag only) | yes |
| V1 | polarity | yes |
| V2 | pixel addresses: keyed eight-round mixed-radix Feistel network on Z_W × Z_H, fresh tables every packet | yes |
| V3 | V2 + polarity + low six timestamp bits; optional dummy-event padding | yes |
| V4 | whole payload with Ascon-AEAD128 (baseline) | no |

Because every Feistel round adds modulo the sensor width or height, the permutation never leaves the sensor's
address range: no cycle walking, a fixed latency of 16 clocks and one event per clock.

| What | Where |
|---|---|
| Design contract: threat model, packet layout, keys and nonces, receiver rules, register map, experiments and their pass criteria | `docs/neuro/DESIGN.md` |
| Golden model (sender, receiver, Feistel, padding) and reimplemented baselines (Du 2021, Zhang 2024) | `software/neuro/` |
| RTL (`nv_top` and its blocks) and cocotb testbenches | `hardware/rtl/neuro/`, `hardware/tb/neuro/` |
| Vivado flow (post-route, power, block design) | `hardware/vivado/neuro/run_vivado_neuro.py` |
| PYNQ-Z2 driver, first contact, replay | `software/system/board/neuro/` |
| One script per experiment | `experiments/neuro_*.py` (table in `experiments/README.md`) |
| Every finished run, with commit, command and SHA-256 manifest | `results/neuro/` (its README lists each run) |

Headline results, each from a script in `results/neuro/`:

* Post-route on the xc7z020 (`N2_vivado_169f7e3`): the permutation takes 389 LUTs at 123.3 MHz against 1046 LUTs
  for a cycle-walking baseline (`N2c_walk_mask_b205ad2`); the complete encryptor with two Ascon rounds per clock
  authenticates 82.5 million events per second at 103.1 MHz.
* PYNQ-Z2 board (`N10_board_211ee94`): 7/7 first-contact cases and every DMA replay bit-exact against the model;
  72.5–84.8 million words per second while input is offered.
* Event-ReId person re-identification (`N12_reid_22819cb`): rank-1 23.4 % on the clear stream, 6.9 % on V3
  (chance about 9 %); reconstruction from V2/V3 is worse than a predictor that sees only the event counts
  (`B_N3_3c2bfe5`).
* Active attacks (`A_full`): injection, bit flips, replay, splice, downgrade and flooding detected in 200 of 200
  trials each.

Run the model and RTL tests with `make test` (Icarus Verilog 12); the GPU experiments run on Kaggle with
`software/system/kaggle/kaggle_neuro.py`, and `software/scripts/get_events.py` downloads the public datasets
(Event-ReId, DVS Gesture, N-MNIST) with checksums. No recording of a person is stored in this repository.

## Data and privacy

The open sources (the Blender Foundation films and the Kodak images) can be downloaded and rerun. The four
private clips are copyrighted and are not distributed; they are identified by SHA-256 in
`software/system/clips_manifest.md`, and no frame of them is stored or shown. The key in `software/configs/default.toml` is a
public demo key; a deployment generates its own (`python software/scripts/demo_key.py`).
