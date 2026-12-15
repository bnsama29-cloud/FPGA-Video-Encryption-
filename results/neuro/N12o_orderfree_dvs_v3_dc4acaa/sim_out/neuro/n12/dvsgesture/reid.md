# N12 person re-identification on DVS Gesture (users)

1341 recordings, identities 23 train / 6 test; 264 test recordings (one sample each), retrieval against every other test recording except the same user and gesture (AnonyNoise's gallery rule); chance rank-1 about 17 %. Recipe orderfree: order-free network (Deep Sets over the addresses of each 1024 µs packet, conv over packets; input 256 packets x 64 addresses x 7 address features, positions never used), cross-entropy, AdamW 0.001 cosine, 40 epochs, seeds [0, 1, 2]; mean and 95 % interval in %.

| view | rank-1, trained on the view | mAP, trained on the view | rank-1, clear-trained net | mAP, clear-trained net |
|---|---|---|---|---|
| clear | 26.8 [22.9, 30.7] | 20.8 [20.6, 21.1] | - | - |
| V3 | 29.4 [28.0, 30.9] | 21.0 [20.6, 21.4] | 30.8 [30.3, 31.4] | 20.6 [20.2, 20.9] |

clear = what the key holder gets (decryption is exact). counts only = every event at a random position and polarity: the public count series alone. Published reference points (their protocol, their split): Ahmad et al. ICCV 2023 Event-ReId re-id rank-1 63.7 % on raw events; AnonyNoise WACV 2025 retrained attacker, Event-ReId top-1 59.1 % raw / 38.6 % anonymised, DVS Gesture 98.3 % raw / 40.0 % anonymised.
