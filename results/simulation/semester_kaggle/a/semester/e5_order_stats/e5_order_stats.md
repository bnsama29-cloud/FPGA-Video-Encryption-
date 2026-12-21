# E5 segment order statistics (X31)

Order from: C (fast_e5). One key, frame counters 0..N-1; key sensitivity over the first 500 frames.

| Size | Segments | Permutation space (bits) | Frames | Seg. 0 uniform (chi2, p) | Seg. n/2 uniform (chi2, p) | Fixed points / frame | Same position, next frame (ideal) | Corr. next frame (mean, max abs, share over 3/sqrt(n)) | Key 1 bit apart: same position, corr. |
|---|---|---|---|---|---|---|---|---|---|
| 320x240 | 300 | 2041.3 | 5000 | 26.44, 0.1184 | 14.74, 0.7387 | 0.997 | 0.00336 (0.00333) | 0.0007, 0.2421, 0.0034 | 0.00334, -0.0032 |
| 640x480 | 1200 | 10549.8 | 5000 | 15.85, 0.6674 | 32.95, 0.0243 | 1.018 | 0.00084 (0.00083) | -0.0004, 0.1039, 0.0024 | 0.0008, 0.0007 |
| 1280x720 | 3600 | 37343.1 | 5000 | 19.63, 0.417 | 15.9, 0.6637 | 1.011 | 0.00028 (0.00028) | 0.0001, 0.0601, 0.003 | 0.00026, -0.0009 |
| 1920x1088 | 8160 | 94269.4 | 5000 | 18.23, 0.507 | 30.49, 0.0459 | 1.002 | 0.00012 (0.00012) | -0.0002, 0.043, 0.0032 | 0.00012, 0.0007 |

A uniform keyed order gives p well above 0.01, about one fixed point per frame, a same-position share near 1/n, a mean correlation near 0 and about 0.3 % of frames over the 3/sqrt(n) bound (normal tail).
