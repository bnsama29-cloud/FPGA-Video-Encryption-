# N12 person re-identification on DVS Gesture (users)

1341 recordings, identities 23 train / 6 test; 264 test recordings (one sample each), retrieval against every other test recording except the same user and gesture (AnonyNoise's gallery rule); chance rank-1 about 17 %. Recipe orderfree: order-free network (Deep Sets over the addresses of each 1024 µs packet, conv over packets; input 256 packets x 64 addresses x 7 address features, positions never used), cross-entropy, AdamW 0.001 cosine, 40 epochs, seeds [0, 1, 2]; mean and 95 % interval in %.

| view | rank-1, trained on the view | mAP, trained on the view | rank-1, clear-trained net | mAP, clear-trained net |
|---|---|---|---|---|
| clear | 27.8 [23.4, 32.1] | 20.8 [20.7, 20.9] | - | - |
| counts only | 27.4 [25.0, 29.8] | 20.8 [20.5, 21.0] | 27.0 [25.9, 28.1] | 20.5 [20.3, 20.8] |

clear = what the key holder gets (decryption is exact). counts only = every event at a random position and polarity: the public count series alone. Published reference points (their protocol, their split): Ahmad et al. ICCV 2023 Event-ReId re-id rank-1 63.7 % on raw events; AnonyNoise WACV 2025 retrained attacker, Event-ReId top-1 59.1 % raw / 38.6 % anonymised, DVS Gesture 98.3 % raw / 40.0 % anonymised.
