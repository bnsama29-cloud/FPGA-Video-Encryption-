# N6 model selection

Training split only: 835 recordings to fit, 242 of held-out users ['train/user06', 'train/user08', 'train/user11', 'train/user13', 'train/user17'] to score. Median 309702 events and 6.36 s per recording (max 1594557 events); class counts [97, 98, 98, 98, 98, 98, 98, 98, 98, 98, 98].

| candidate | round | config | held-out accuracy per seed | mean | train s |
|---|---|---|---|---|---|
| H_rn18_win8 | 4 | {'nb': 8, 'arch': 'resnet18', 'epochs': 40, 'shift': 4, 'down': 2, 'n_win': 8, 'win_us': 1000000} | 0.955 / 0.946 | 0.950 | 304.6 |

Chosen: H_rn18_win8 (mean 0.950) of 1 candidates over 1 selection round(s) on the same held-out users (report the count: choosing the best of several on one split is itself optimistic); gate of the full run on the test split: 0.9.

| view | sealing s per recording (mean) |
|---|---|
| V1 | 7.9 |
| V2 | 48.9 |
| V3 | 9.9 |
| V4 | 6.8 |
| Du 2021 | 0.0 |
| Zhang 2024 | 0.2 |

Estimated sealing of the full N6 run (300 + 264 recordings, 4 processes): 2.9 h.
