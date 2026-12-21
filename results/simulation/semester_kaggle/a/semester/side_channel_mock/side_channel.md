# Side channel: fixed-vs-random Welch t (X32)

Source: sim_out/semester/side_channel_mock/capture.csv; board: False; size 352x288; mode 2. |t| > 4.5 = the measure separates the two classes.

| Test | Measure | n fixed / random | Mean fixed | Mean random | t | Separates? |
|---|---|---|---|---|---|---|
| content | scan_bytes | 214 / 186 | 16401.33 | 17189.34 | -22.04 | YES |
| content | wall_us | 214 / 186 | 1013739.8 | 1022936.31 | -7.42 | YES |
| key | scan_bytes | 187 / 213 | 16401.89 | 16401.62 | 0.6 | no |
| key | wall_us | 187 / 213 | 1012434.03 | 1012792.7 | -0.28 | no |
| mode | scan_bytes | 194 / 206 | 16411.0 | 16401.63 | 28.13 | YES |
| mode | wall_us | 194 / 206 | 962852.25 | 1014310.77 | -45.87 | YES |
