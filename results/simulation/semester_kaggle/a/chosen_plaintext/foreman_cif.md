### R8: chosen-plaintext permutation transferred to the next frame (foreman_cif, 6 frame pairs, 396 tiles)

| Attacker's picture of frame t+1 | Tiles in place | Edge corr. | SSIM |
|---|---|---|---|
| as seen | 0.2 % | 0.000 | 0.223 |
| key-only shuffle | 100.0 % | 0.406 | 0.326 |
| E5 (per frame) | 0.2 % | 0.004 | 0.224 |

The attacker is given the exact permutation of frame t (a perfect chosen-plaintext step). Key-only shuffle: that permutation is also frame t+1's (oracle).
