# N10 board (PYNQ-Z2)

First contact (board): VERSION 4e560151, build {'pad': True, 'U': 2, 'L': 1}, 7/7 cases bit-exact.

| recording | mode | backend | level | T µs | words in | packets | bit-exact | PL Mwords/s | PL busy Mwords/s | end-to-end Mwords/s | IN_WAIT | OUT_STALL | TABLE_WAIT | KS_WAIT |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| synthetic | max-rate | board | 0 | 1024 | 23122 | 198 | yes | 0.05407 | 84.77 | 0.05408 | 0.9994 | 0.4394 | 0 | 0 |
| synthetic | max-rate | board | 1 | 1024 | 23122 | 198 | yes | 0.05471 | 77.53 | 0.05473 | 0.9993 | 0.4398 | 0 | 6.027e-05 |
| synthetic | max-rate | board | 2 | 1024 | 23122 | 198 | yes | 0.05771 | 78.8 | 0.05773 | 0.9993 | 0.436 | 5.149e-05 | 0 |
| synthetic | max-rate | board | 3 | 1024 | 23122 | 198 | yes | 0.05528 | 72.54 | 0.05529 | 0.9992 | 0.4371 | 4.932e-05 | 6.058e-05 |
| synthetic | max-rate | board | 4 | 1024 | 23122 | 198 | yes | 0.05718 | 84.77 | 0.05719 | 0.9993 | 0.4376 | 0 | 0 |
| synthetic | timed (ARM-paced) | board | 3 | 1024 | 23122 | 198 | yes | 0.05398 | 72.54 | 0.054 | 0.9993 | 0.4347 | 4.816e-05 | 5.916e-05 |

PL Mwords/s: WORDS_IN over CYCLES since ENABLE (includes the clocks the encryptor waited for the ARM to send input, IN_WAIT); PL busy Mwords/s: over CYCLES - IN_WAIT, the fabric's rate while it has input; end-to-end: words over the ARM's wall time (Python driver + DMA).
