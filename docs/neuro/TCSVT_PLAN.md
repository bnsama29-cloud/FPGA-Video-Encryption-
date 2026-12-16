# Paper 2 to IEEE TCSVT: submission plan (14 Dec 2026)

Target chosen 14 Dec 2026. This file lists what a TCSVT reviewer will ask, what in this repository answers it,
and what still has to be run. Numbers here are copied from result files named next to them; rerun the script
before quoting any of them in the paper.

## 1. Claim

Keep the combination claim of DESIGN §1.6 exactly: standard AEAD (Ascon-AEAD128) with a tag per packet, format
preservation of EVT 2.0 payloads, and FPGA implementation at one event per clock. Never "first event encryption"
(Du 2021) and never "first hardware event privacy" (SECAM, optical). LITERATURE §6: rerun the IEEE Xplore and
Scopus search before submission.

## 2. Reviewer risks and their answers

| # | Risk | Answer in this repository | Still needed |
|---|---|---|---|
| R1 | "Fresh random permutation per packet" is asserted, not proven | DESIGN §4.3.6: packet independence follows from the Ascon PRF assumption; within a packet the provable Feistel bounds are vacuous (Black-Rogaway advantage 1/2 at about 20 queries), so the argument rests on the best known attacks (Durak-Vaudenay) plus freshness, as FF1's does. N8: distinct addresses per 1024 µs packet median 40, max 198, against 2,896 known pairs for the 4-round attack (`results/neuro/A_full/.../n8/perm_strength.md`); N14/N15 reduced rounds and margin | Paper text: state §4.3.6 verbatim; never write "random permutation" or "IND-CPA" for V2/V3 |
| R2 | Per-pixel timing lets an attacker re-link neighbours (jigsaw / topology recovery) | N4b with chance level, ideal relabelling, strongest-partner linker and neighbour availability (bug #85); full run saved as `results/neuro/N4b_topology_dc4acaa` (plain = V2 = ideal, all near chance). Since a per-packet attack cannot tell plain from V2 by construction, N4c pools evidence over 200 packets and scores held-out packets, with a static-table ablation (`neuro_topology_pooled.py`) | Kaggle PART A, `ONLY="N4c eventreid,N4c dvsgesture,N4c nmnist"` (CPU) |
| R3 | Permutation-invariant (order-free) classifiers on ciphertext | N5 (counts), N12 counts-only re-id (Event-ReId 5.5 % rank-1, chance about 9 %) | Code done: `neuro_reid.py --recipe orderfree` (Deep Sets over per-packet address features). Run on Kaggle: PART B, `STEPS=n12`, `N12_DATASETS=eventreid,dvsgesture`, `N12_ARGS='--recipe orderfree --views V2 V3 "counts only"'` |
| R4 | Gait identification from events | Event-ReId is people walking past four cameras, so N12 already measures identity from walking motion, with three attackers: ResNet-50 on event frames, E2VID-then-identify, and the order-free network that sees only per-pixel timing (R3) | DVS128-Gait (Wang et al., CVPR 2019 / TPAMI) is distributed only through Baidu Pan (github.com/zhangxiann/TPAMI_Gait_Identification, checked 14 Dec 2026), with no licence stated, so it cannot be fetched reproducibly on Kaggle. Add it only if a copy is obtained by hand; otherwise state this in the paper |
| R5 | Modern event-to-video models | N3 with E2VID and FireNet | Optional: one newer model if its weights are public |
| R6 | FF3-1 baseline | none used: FF3 appears only as small-domain attack literature; FF1 discussed under SP 800-38G Rev. 1 2pd | nothing |
| R7 | Side channel only simulated | N16 simulated TVLA, PROLEAD; DESIGN §9.2 item 10 (pre-silicon, bug #84 is a known DOM pitfall) | Measured TVLA after the board run (optional for first submission) |
| R8 | EVT 3.0 | DESIGN §9.2 item 6 with the N11 EVT 3.0 sizes | nothing beyond the limitation text |
| R9 | Utility on DVS Gesture | N6 N-MNIST passes the gate; DVS Gesture fails it (clean 0.73 < 0.90) | Code done: selection round 4, `H_rn18_win8` (windowed training, clip-level vote). Kaggle PART C: `STEPS=n6sel` with `--candidates H_rn18_win8`; won with 0.950 on the held-out users (`results/neuro/N6sel_dvs_r4_7047eb5`), now in CONFIG; full N6 run next |
| R10 | "Measured on PYNQ-Z2" | N2 Vivado post-route; board driver and mock first contact ready (bug #86 fixed) | N10 board run (`system.board.neuro.nv_first_contact`, then `nv_replay`) |

## 3. Citation checks for the manuscript (main.tex is not in this repository)

- Event-ReId dataset: `ahmad2023iccv` (ICCV 2023). The WACV Workshop paper is `ahmad2022wacvw` ("Event-driven
  Re-Id"); cite each for what it is.
- AnonyNoise: `bendig2025wacv`, through arXiv 2411.16440 (proceedings DOI unverified).
- `hu2024apr`: in-sensor encryption with light-driven memristors, not an event-camera stream scheme.
- Every reference the external review tagged as from memory: verify in Crossref before citing; LITERATURE.md
  holds only what was opened.

## 4. Order of work

1. Code here, verified on synthetic data: N4b (done, bug #85), order-free attacker (R3), gait (R4), DVS Gesture
   classifier (R9).
2. Kaggle, three accounts in parallel: N4b rerun; R3; R4; R9.
3. Board day: N10 (R10), then measured TVLA if time allows (R7).
4. Paper text: R1, R6, R7, R8 wording and §3 citation checks.
