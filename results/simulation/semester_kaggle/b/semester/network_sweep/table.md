# Network sweep: network_sweep

| Level | Loss | Jitter (ms) | Mitigated | Time to mitigate (s) | First rejection (s) | False alarms / calm windows | Frames ok | Latency median (ms) |
|---|---|---|---|---|---|---|---|---|
| loss0_jit0_del20 | 0.0 | 0.0 | 5/5 | 1.097 | 0.071 | 0 / 68 | 0.8318 | 76 |
| loss0_jit10_del20 | 0.0 | 10.0 | 5/5 | 0.692 | 0.063 | 0 / 69 | 0.834 | 14 |
| loss0_jit30_del20 | 0.0 | 30.0 | 5/5 | 0.628 | 0.158 | 0 / 69 | 0.8235 | 97 |
| loss0.01_jit0_del20 | 0.01 | 0.0 | 5/5 | 0.62 | 0.067 | 0 / 69 | 0.8361 | 14 |
| loss0.01_jit10_del20 | 0.01 | 10.0 | 5/5 | 0.645 | 0.072 | 0 / 69 | 0.8333 | 49 |
| loss0.01_jit30_del20 | 0.01 | 30.0 | 5/5 | 0.671 | 0.113 | 0 / 69 | 0.8163 | 97 |
| loss0.02_jit0_del20 | 0.02 | 0.0 | 5/5 | 0.597 | 0.106 | 0 / 69 | 0.8404 | 26 |
| loss0.02_jit10_del20 | 0.02 | 10.0 | 5/5 | 0.66 | 0.081 | 0 / 69 | 0.8337 | 50 |
| loss0.02_jit30_del20 | 0.02 | 30.0 | 5/5 | 0.622 | 0.161 | 0 / 69 | 0.8228 | 93 |
| loss0.05_jit0_del20 | 0.05 | 0.0 | 5/5 | 0.781 | 0.185 | 0 / 69 | 0.8467 | 25 |
| loss0.05_jit10_del20 | 0.05 | 10.0 | 5/5 | 0.823 | 0.196 | 0 / 69 | 0.8397 | 48 |
| loss0.05_jit30_del20 | 0.05 | 30.0 | 5/5 | 0.618 | 0.153 | 0 / 69 | 0.8311 | 90 |
| loss0.1_jit0_del20 | 0.1 | 0.0 | 5/5 | 0.792 | 0.24 | 0 / 69 | 0.8353 | 25 |
| loss0.1_jit10_del20 | 0.1 | 10.0 | 5/5 | 1.048 | 0.255 | 0 / 69 | 0.8399 | 48 |
| loss0.1_jit30_del20 | 0.1 | 30.0 | 5/5 | 0.647 | 0.171 | 0 / 69 | 0.8305 | 88 |
| loss0.2_jit0_del20 | 0.2 | 0.0 | 5/5 | 1.028 | 1.281 | 16 / 69 | 0.874 | 134 |
| loss0.2_jit10_del20 | 0.2 | 10.0 | 5/5 | 0.671 | 0.241 | 17 / 69 | 0.8185 | 151 |
| loss0.2_jit30_del20 | 0.2 | 30.0 | 5/5 | 0.615 | 0.296 | 5 / 69 | 0.8711 | 148 |

False alarms are windows outside every attack (plus the hold time) where the sender's threat score reached 0.5. Lost frames under benign loss are expected; they must not count as an attack.
