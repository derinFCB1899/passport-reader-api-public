# Seven identity fields from `POST /extract`

The `sbm-synthetic-td3-v1` test split has 10 images from 4 source groups. Related images can share an identity.

Each row counts seven decisions per image. Precision is the share of returned values that are correct. Recall is the share of readable values recovered correctly. A dash means the denominator is zero. A null on a readable field counts as a miss.

| Configuration | Correct / readable | Returned | Precision | Recall | Wrong values | Misses | Unsupported fills / unavailable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tesseract fast | 50/60 | 54 | 92.6% | 83.3% | 4 | 6 | 0/10 |
| Tesseract best | 49/60 | 54 | 90.7% | 81.7% | 5 | 6 | 0/10 |
| qwen3-vl-2b (FP16) | 0/60 | 0 | — | 0.0% | 0 | 60 | 0/10 |
| docvl-qwen3-2b (FP16) | 0/60 | 0 | — | 0.0% | 0 | 60 | 0/10 |
| qwen3-vl-2b (NF4) | 0/60 | 0 | — | 0.0% | 0 | 60 | 0/10 |

## Correct values per readable field

| Field | Tesseract fast | Tesseract best | qwen3-vl-2b (FP16) | docvl-qwen3-2b (FP16) | qwen3-vl-2b (NF4) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `given_names` | 4/8 | 4/8 | 0/8 | 0/8 | 0/8 |
| `surname` | 6/8 | 6/8 | 0/8 | 0/8 | 0/8 |
| `passport_number` | 7/8 | 7/8 | 0/8 | 0/8 | 0/8 |
| `nationality` | 9/9 | 9/9 | 0/9 | 0/9 | 0/9 |
| `date_of_birth` | 7/9 | 7/9 | 0/9 | 0/9 | 0/9 |
| `sex` | 9/9 | 9/9 | 0/9 | 0/9 | 0/9 |
| `date_of_expiry` | 8/9 | 7/9 | 0/9 | 0/9 | 0/9 |

Names preserve accents during scoring. Reported dates use the full ISO year. Results apply to the complete extraction and validation process. A model can read characters that the service ultimately withholds.
