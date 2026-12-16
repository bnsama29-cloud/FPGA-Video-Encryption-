# N10 board (PYNQ-Z2)

First contact (board): VERSION 4e560151, build {'pad': True, 'U': 2, 'L': 1}, 7/7 cases bit-exact.

| recording | mode | backend | level | T µs | words in | packets | bit-exact | PL Mwords/s | PL busy Mwords/s | end-to-end Mwords/s | IN_WAIT | OUT_STALL | TABLE_WAIT | KS_WAIT |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dvsgesture_1s | max-rate | board | 0 | 1024 | 31978 | 979 | yes | 0.06129 | 0.0868 | 0.0613 | 0.2939 | 0.7123 | 0 | 0 |
| dvsgesture_1s | max-rate | board | 1 | 1024 | 31978 | 979 | yes | 0.05987 | 0.0871 | 0.05988 | 0.3126 | 0.6942 | 0 | 0.0001962 |
| dvsgesture_1s | max-rate | board | 2 | 1024 | 31978 | 979 | yes | 0.06107 | 0.08656 | 0.06109 | 0.2944 | 0.7118 | 0.004095 | 0 |
| dvsgesture_1s | max-rate | board | 3 | 1024 | 31978 | 979 | yes | 0.05864 | 0.08302 | 0.05865 | 0.2937 | 0.7128 | 0.003926 | 0.000177 |
| dvsgesture_1s | max-rate | board | 4 | 1024 | 31978 | 979 | yes | 0.05836 | 0.08248 | 0.05837 | 0.2925 | 0.7133 | 0 | 0 |
| dvsgesture_1s | timed (ARM-paced) | board | 3 | 1024 | 31978 | 979 | yes | 0.01785 | 47.77 | 0.01785 | 0.9996 | 0.2643 | 1.151e-05 | 6.895e-05 |
| synthetic | max-rate | board | 0 | 1024 | 23122 | 198 | yes | 0.154 | 0.311 | 0.1541 | 0.505 | 0.5069 | 0 | 0 |
| synthetic | max-rate | board | 1 | 1024 | 23122 | 198 | yes | 0.1497 | 0.2975 | 0.1498 | 0.4968 | 0.5157 | 0 | 0.0001562 |
| synthetic | max-rate | board | 2 | 1024 | 23122 | 198 | yes | 0.1497 | 0.2968 | 0.1498 | 0.4955 | 0.5164 | 0.001981 | 0 |
| synthetic | max-rate | board | 3 | 1024 | 23122 | 198 | yes | 0.1508 | 0.3011 | 0.1509 | 0.4992 | 0.5127 | 0.001996 | 0.0001503 |
| synthetic | max-rate | board | 4 | 1024 | 23122 | 198 | yes | 0.1501 | 0.2981 | 0.1502 | 0.4965 | 0.5136 | 0 | 0 |
| synthetic | timed (ARM-paced) | board | 3 | 1024 | 23122 | 198 | yes | 0.05523 | 72.54 | 0.05524 | 0.9992 | 0.2342 | 4.928e-05 | 6.053e-05 |

PL Mwords/s: WORDS_IN over CYCLES since ENABLE (includes the clocks the encryptor waited for the ARM to send input, IN_WAIT); PL busy Mwords/s: over CYCLES - IN_WAIT, the fabric's rate while it has input; end-to-end: words over the ARM's wall time (Python driver + DMA).
