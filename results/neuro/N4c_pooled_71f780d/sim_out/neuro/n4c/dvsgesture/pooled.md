# N4c pooled topology attack

The attacker pools co-activation counts over the training packets of a recording and links every seen address to its most frequent partner; scored on held-out packets. precision: fraction of links whose true pixels are 4-neighbours; chance: the same for a uniformly drawn partner; coverage: fraction of active addresses whose learned partner is active. static = one table set for every packet (ablation); ideal = fresh random relabelling per packet.

| T µs | dt µs | view | train packets | test packets | clusters | precision | chance | coverage |
|---|---|---|---|---|---|---|---|---|
| 1024 | 20 | plain | 200 | 986 | 6 | 0.020 [0.009, 0.031] | 0.008 [0.007, 0.009] | 0.044 [0.038, 0.056] |
| 1024 | 20 | static | 200 | 994 | 6 | 0.019 [0.009, 0.032] | 0.007 [0.006, 0.009] | 0.045 [0.039, 0.058] |
| 1024 | 20 | V2 | 200 | 221 | 6 | 0.005 [0.000, 0.021] | 0.004 [0.003, 0.005] | 0.015 [0.013, 0.018] |
| 1024 | 20 | ideal | 200 | 234 | 6 | 0.009 [0.000, 0.021] | 0.005 [0.004, 0.006] | 0.015 [0.012, 0.019] |
