# N6 task accuracy

Clean model ({'nb': 8, 'arch': 'resnet18', 'epochs': 40, 'shift': 4, 'down': 2, 'n_win': 8, 'win_us': 1000000}): 1077 training / 264 test samples; ciphertext rows and decryption check: a fixed subset of 300 / 264, with a clear reference trained on the same subset. Decryption check: 64 of 64 test samples decrypt event-equal (V3). Gate: clean 0.973 vs 0.9 -> pass. Chance 0.091. SNN rows: run with --config N_snn10.

| view | (i) clear-trained on cipher | (ii) cipher-trained | (ii) - chance |
|---|---|---|---|
| clear (clean) | 0.973 [0.973, 0.973] | - | - |
| clear, trained on the subset | - | 0.958 [0.942, 0.975] | 0.867 [0.851, 0.884] |
| V1 | 0.973 [0.964, 0.983] | 0.961 [0.923, 0.999] | 0.870 [0.832, 0.908] |
| V2 | 0.091 [0.091, 0.091] | 0.364 [0.345, 0.382] | 0.273 [0.254, 0.292] |
| V3 | 0.091 [0.091, 0.091] | 0.316 [0.262, 0.369] | 0.225 [0.171, 0.278] |
| V4 | 0.091 [0.091, 0.091] | 0.091 [0.091, 0.091] | 0.000 [0.000, 0.000] |
| Du 2021 | 0.091 [0.091, 0.091] | 0.306 [0.258, 0.353] | 0.215 [0.167, 0.262] |
| Zhang 2024 | 0.955 [0.936, 0.973] | 0.939 [0.911, 0.968] | 0.848 [0.820, 0.877] |
