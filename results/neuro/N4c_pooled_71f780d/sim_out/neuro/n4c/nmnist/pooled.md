# N4c pooled topology attack

The attacker pools co-activation counts over the training packets of a recording and links every seen address to its most frequent partner; scored on held-out packets. precision: fraction of links whose true pixels are 4-neighbours; chance: the same for a uniformly drawn partner; coverage: fraction of active addresses whose learned partner is active. static = one table set for every packet (ablation); ideal = fresh random relabelling per packet.

| T µs | dt µs | view | train packets | test packets | clusters | precision | chance | coverage |
|---|---|---|---|---|---|---|---|---|
| 1024 | 20 | plain | 200 | 825 | 39 | 0.083 [0.061, 0.105] | 0.028 [0.025, 0.032] | 0.095 [0.089, 0.100] |
| 1024 | 20 | static | 200 | 841 | 39 | 0.085 [0.065, 0.107] | 0.029 [0.025, 0.032] | 0.098 [0.091, 0.104] |
| 1024 | 20 | V2 | 200 | 260 | 38 | 0.012 [0.002, 0.022] | 0.021 [0.018, 0.025] | 0.054 [0.050, 0.059] |
| 1024 | 20 | ideal | 200 | 289 | 38 | 0.020 [0.010, 0.036] | 0.023 [0.019, 0.027] | 0.057 [0.053, 0.063] |
