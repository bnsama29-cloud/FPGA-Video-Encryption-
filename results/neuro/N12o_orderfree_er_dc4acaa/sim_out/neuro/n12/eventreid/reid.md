# N12 person re-identification on Event-ReId

132 recordings, identities 22 train / 11 test; 880 test frames (33.3 ms each, up to 20 per recording), cross-camera retrieval; chance rank-1 about 9 %. Recipe orderfree: order-free network (Deep Sets over the addresses of each 1024 µs packet, conv over packets; input 256 packets x 64 addresses x 7 address features, positions never used), cross-entropy, AdamW 0.001 cosine, 40 epochs, seeds [0, 1, 2]; mean and 95 % interval in %.

| view | rank-1, trained on the view | mAP, trained on the view | rank-1, clear-trained net | mAP, clear-trained net |
|---|---|---|---|---|
| clear | 8.2 [7.4, 9.1] | 9.9 [9.9, 10.0] | - | - |
| V2 | 8.2 [4.2, 12.1] | 9.9 [9.9, 10.0] | 8.2 [7.4, 9.1] | 9.9 [9.9, 10.0] |
| V3 | 7.0 [5.6, 8.4] | 9.9 [9.8, 10.0] | 7.6 [6.1, 9.1] | 10.0 [9.9, 10.0] |
| counts only | 6.7 [4.5, 8.9] | 9.9 [9.9, 9.9] | 7.5 [6.2, 8.8] | 9.8 [9.7, 10.0] |

clear = what the key holder gets (decryption is exact). counts only = every event at a random position and polarity: the public count series alone. Published reference points (their protocol, their split): Ahmad et al. ICCV 2023 Event-ReId re-id rank-1 63.7 % on raw events; AnonyNoise WACV 2025 retrained attacker, Event-ReId top-1 59.1 % raw / 38.6 % anonymised, DVS Gesture 98.3 % raw / 40.0 % anonymised.
