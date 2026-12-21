# Several cameras on one machine

Scenario calm.json, 4 CPU cores.

| Cameras | frames verified per camera | latency median (ms) | worst p95 (ms) | false alarms | CPU load |
|---|---|---|---|---|---|
| 1 | 594 | 12 | 76 | 0/59 | 30 % |
| 2 | 536 | 12.0 | 120 | 0/118 | 65 % |
| 4 | 281 | 14.0 | 239 | 0/232 | 100 % |
| 8 | 134 | 15.5 | 374 | 0/453 | 100 % |
