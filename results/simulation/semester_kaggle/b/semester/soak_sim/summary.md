# Soak run: soak_sim (X35)

| Measure | Value |
|---|---|
| minutes | 360 |
| hours | 6.0 |
| frames_ok | 215094 |
| frames_lost | 61 |
| rejected_total | 564 |
| rejected_in_calm_minutes | 0 |
| late_in_calm_minutes | 57 |
| false_alarm_windows | 0 |
| windows | 21599 |
| rekeys | 43 |
| last_epoch | 43.0 |
| attack_minutes | 11 |
| fps_first_hour | 9.97 |
| fps_last_hour | 9.98 |
| latency_median_first_hour | 11.93 |
| latency_median_last_hour | 11.72 |
| temp_first_hour | None |
| temp_last_hour | None |
| temp_max | None |
| rss_first_mb | 188.1 |
| rss_last_mb | 211.3 |
| worst_calm_minute | 1 |
| worst_calm_minute_rejected | 0 |

Rejected frames in calm minutes (tag mismatch, replay, malformed, stale epoch) must be 0; late frames (valid, but overtaken by a newer frame) come from benign reordering and are listed apart; fps and latency in the last hour should match the first hour; memory should not grow.
