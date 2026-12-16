# N4c pooled topology attack

The attacker pools co-activation counts over the training packets of a recording and links every seen address to its most frequent partner; scored on held-out packets. precision: fraction of links whose true pixels are 4-neighbours; chance: the same for a uniformly drawn partner; coverage: fraction of active addresses whose learned partner is active. static = one table set for every packet (ablation); ideal = fresh random relabelling per packet.

| T µs | dt µs | view | train packets | test packets | clusters | precision | chance | coverage |
|---|---|---|---|---|---|---|---|---|
| 1024 | 20 | plain | 200 | 1110 | 30 | 0.038 [0.026, 0.051] | 0.004 [0.003, 0.005] | 0.081 [0.042, 0.134] |
| 1024 | 20 | static | 200 | 1105 | 30 | 0.037 [0.024, 0.050] | 0.004 [0.004, 0.005] | 0.081 [0.042, 0.135] |
| 1024 | 20 | V2 | 200 | 45 | 12 | 0.000 [0.000, 0.000] | 0.002 [0.001, 0.004] | 0.003 [0.003, 0.005] |
| 1024 | 20 | ideal | 200 | 42 | 9 | 0.000 [0.000, 0.000] | 0.002 [0.001, 0.003] | 0.003 [0.003, 0.004] |
