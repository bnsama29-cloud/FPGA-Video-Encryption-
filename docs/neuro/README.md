# Paper 2: authenticated, format-preserving encryption of event-camera streams

**What it is.** A sensor-side encryptor for event-camera (DVS) data on the PYNQ-Z2 (xc7z020clg400-1, 100 MHz).
It cuts an EVT 2.0 word stream into 1024 µs packets, protects each packet at one of five levels and appends one
16-byte Ascon-AEAD128 tag (NIST SP 800-232) per packet. Paper 1 (the JPEG/MJPEG encoder in this repository)
provides the Ascon core, the keystream generator, the key exchange and the nonce layout; paper 2 reuses them
without editing them. Target journal: *IEEE Transactions on Circuits and Systems for Video Technology* (TCSVT),
chosen 14 Dec 2026 (was *Neuromorphic Computing and Engineering*, IOP). Submission plan: `TCSVT_PLAN.md`.

| Level | Protects | Payload stays EVT 2.0 |
|---|---|---|
| V0 | tag only | yes |
| V1 | polarity (keystream XOR) | yes (hides polarity only) |
| V2 | positions: keyed mixed-radix Feistel on Z_W × Z_H, new tables every packet, fixed latency | yes |
| V3 | V2 + polarity + low 6 timestamp bits; optional dummy-event padding | yes |
| V4 | full AEAD of payload and trailer (baseline) | no |

**Status (14 Dec 2026).** Contract n1, revision 2. Model, RTL and all experiment programs are written; `nv_top` is
bit-exact against the model on every `neuro.vectors` case. Kaggle runs N3-N6, N8, N9, N11, N12 and Vivado N2 are in
`results/neuro/` (see its README). Board run N10 done on 16 Dec 2026 (`results/neuro/N10_board_211ee94`: first contact 7/7 and every replay
bit-exact, PL busy 72.5-84.8 M words/s at 100 MHz); rerun N10b the same day with the receive ring and 1 s of real
DVS Gesture data (`results/neuro/N10b_board_d6c6f1f`: all bit-exact, end-to-end 0.15 M words/s synthetic, 0.06 real). Still open: the
DVS Gesture utility gate of N6 (clean accuracy 0.73 < 0.90), and the TCSVT review items in `TCSVT_PLAN.md`.

**Where things live** (all inside the six top-level folders; full layout in `DESIGN.md` §10):

| Path | Contents |
|---|---|
| `docs/neuro/DESIGN.md` | The contract: threat model, packet layout, keys and nonces, receiver rules, levels, padding, hardware pipeline, register map, model API, experiments N1-N11 with pass criteria |
| `docs/neuro/BASELINES.md` | Du 2021 and Zhang 2024 read from the PDFs, with every choice we had to make marked |
| `docs/neuro/LITERATURE.md` | Every reference, with how it was verified; UNVERIFIED ones marked |
| `docs/neuro/TCSVT_PLAN.md` | TCSVT submission plan: reviewer risks, what each is answered by, runs still needed |
| `docs/neuro/HANDOFF_FPGA.md` | Handoff for finishing the hardware part: setup on a new PC, board run N10 step by step, optional Vivado tables, then the paper |
| `docs/neuro/notes/` | Source notes the design was built from (literature, EVT 2.0 spec, paper-1 crypto, tooling) |
| `software/neuro/` | Golden model (sender, receiver, packets, keys, levels, Feistel, padding), stage view `hw.py`, test cases and vectors `vectors.py`, `stats.py`, `cycle_model.py`, datasets, `baselines/` (Du, Zhang) |
| `hardware/rtl/neuro/` | `nv_top` and its blocks (packetizer, trailer, XOR, Feistel, table generator, FIFO, tag, output mux, registers, U-round Ascon core) |
| `hardware/tb/neuro/` | cocotb tests per block and `test_nv_top.py` (every vector case, random backpressure; `FULL=1` for all 32) |
| `hardware/vivado/neuro/` | N2: `vivado_ooc_neuro.tcl`, `run_vivado_neuro.py` |
| `software/system/board/neuro/` | N10: block-design wrapper and TCL, driver (`MockBackend` = model), first contact, replay |
| `software/system/kaggle/kaggle_neuro.py`, `software/scripts/get_events.py` | Kaggle job (data, N5 cache, N3, N6, N4 and the CPU experiments on real data); dataset download with manifests |
| `experiments/neuro_*.py` | One script per experiment (table in `experiments/README.md`); `experiments/neuro/fpe_design_numbers.py` gives the §4.3 design numbers |

**Order of work.** BASELINES.md → model + tests → vectors → RTL (N1) → laptop experiments (N4b, N7, N8, N9, N11)
→ Kaggle (N5 cache, N3, N6, N4) → Vivado (N2) → board (N10).
