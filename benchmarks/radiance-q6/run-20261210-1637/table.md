| test | llama.cpp fork, UD-Q6_K_XL, MTP 2 | Radiance 2.8, IQ6R, MTP 2 | Radiance 2.8, IQ6R, MTP up to 6 adaptive |
|---|---|---|---|
| decode, short prompt | 133.3 | 217.4 | 220.9 |
| decode at ~2K | 127.1 | 205.9 | 198.9 |
| decode at ~8K | 127.9 | 208.5 | 211.7 |
| decode at ~30K | 120.2 | 213.7 | 194.7 |
| decode at ~60K | 116.6 | 188.3 | 229.0 |
| prefill ~2K | 3005 | 10031 | 9781 |
| prefill ~8K | 3218 | 8617 | 8513 |
| prefill ~30K | 2919 | 8280 | 8227 |
| prefill ~60K | 2928 | 8138 | 8090 |
| 1 / 2 / 4 streams aggregate | 133 / 170 / 180 | 218 / 333 / 402 | 234 / 344 / 383 |
