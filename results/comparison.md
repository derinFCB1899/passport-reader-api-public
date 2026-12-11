# Extraction benchmark

The test split of `sbm-synthetic-td3-v1` contains 10 images from 4 source groups. Each image contributes twelve decisions.

| Configuration | Correct / eligible | Precision | Recall | F1 | Coverage | Wrong visible | Fills / unavailable | Whole images correct |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tesseract fast | 88 / 103 | 95.7% | 85.4% | 90.3% | 89.3% | 4 | 0 / 17 | 4 / 10 |
| Tesseract best | 87 / 103 | 94.6% | 84.5% | 89.2% | 89.3% | 5 | 0 / 17 | 5 / 10 |
| qwen3-vl-2b (FP16) | 0 / 103 | — | 0.0% | 0.0% | 0.0% | 0 | 0 / 17 | 1 / 10 |
| docvl-qwen3-2b (FP16) | 0 / 103 | — | 0.0% | 0.0% | 0.0% | 0 | 0 / 17 | 1 / 10 |
| qwen3-vl-2b (NF4) | 0 / 103 | — | 0.0% | 0.0% | 0.0% | 0 | 0 / 17 | 1 / 10 |

![Normalized field recall](field-performance.png)

## Hardware and timing

| Configuration | OS / CPU | Installed GPU | Median API ms | First request ms | Peak process-tree RSS MiB | Peak CUDA allocated MiB |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Tesseract fast | Windows-11-10.0.26300-SP0 / Intel64 Family 6 Model 154 Stepping 3, GenuineIntel | NVIDIA GeForce RTX 4060 Laptop GPU, 8188 MiB, 596.49 | 5,169.0 | 5,193.9 | 112.1 | — |
| Tesseract best | Windows-11-10.0.26300-SP0 / Intel64 Family 6 Model 154 Stepping 3, GenuineIntel | NVIDIA GeForce RTX 4060 Laptop GPU, 8188 MiB, 596.49 | 8,515.0 | 10,324.1 | 121.9 | — |
| qwen3-vl-2b (FP16) | Windows-10-10.0.26300-SP0 / Intel64 Family 6 Model 154 Stepping 3, GenuineIntel | NVIDIA GeForce RTX 4060 Laptop GPU, 8188 MiB, 596.49 | 232,699.0 | 299,464.1 | 1,347.8 | 4,523.4 |
| docvl-qwen3-2b (FP16) | Windows-10-10.0.26300-SP0 / Intel64 Family 6 Model 154 Stepping 3, GenuineIntel | NVIDIA GeForce RTX 4060 Laptop GPU, 8188 MiB, 596.49 | 252,257.0 | 407,403.2 | 1,351.6 | 4,534.7 |
| qwen3-vl-2b (NF4) | Windows-10-10.0.26300-SP0 / Intel64 Family 6 Model 154 Stepping 3, GenuineIntel | NVIDIA GeForce RTX 4060 Laptop GPU, 8188 MiB, 596.49 | 251,562.7 | 290,817.5 | 1,407.4 | 2,050.6 |

Tesseract uses CPU inference. Peak RSS includes OCR children. Timings cover one in-process API call per image. Consult the machine and package inventory in each JSON for comparisons across hosts.

## Coverage and selective accuracy

| Configuration | Acceptance policy | Eligible coverage | Precision on returned fields | Returned |
| --- | --- | ---: | ---: | ---: |
| Tesseract fast | as returned | 89.3% | 95.7% | 92 |
| Tesseract fast | both zones only | 40.8% | 95.2% | 42 |
| Tesseract best | as returned | 89.3% | 94.6% | 92 |
| Tesseract best | both zones only | 45.6% | 95.7% | 47 |
| qwen3-vl-2b (FP16) | as returned | 0.0% | — | 0 |
| qwen3-vl-2b (FP16) | both zones only | 0.0% | — | 0 |
| docvl-qwen3-2b (FP16) | as returned | 0.0% | — | 0 |
| docvl-qwen3-2b (FP16) | both zones only | 0.0% | — | 0 |
| qwen3-vl-2b (NF4) | as returned | 0.0% | — | 0 |
| qwen3-vl-2b (NF4) | both zones only | 0.0% | — | 0 |

## Outcomes by capture condition

| Configuration | Condition | Correct / eligible | Wrong visible | Visible missed | Unsupported fills |
| --- | --- | ---: | ---: | ---: | ---: |
| Tesseract fast | blur jpeg | 12 / 12 | 0 | 0 | 0 |
| Tesseract fast | clean | 20 / 24 | 2 | 2 | 0 |
| Tesseract fast | conflict | 10 / 11 | 0 | 1 | 0 |
| Tesseract fast | glare | 8 / 12 | 0 | 4 | 0 |
| Tesseract fast | mrz hidden | 11 / 11 | 0 | 0 | 0 |
| Tesseract fast | names hidden | 9 / 9 | 0 | 0 | 0 |
| Tesseract fast | non passport | 0 / 0 | 0 | 0 | 0 |
| Tesseract fast | perspective | 9 / 12 | 2 | 1 | 0 |
| Tesseract fast | rotated | 9 / 12 | 0 | 3 | 0 |
| Tesseract best | blur jpeg | 12 / 12 | 0 | 0 | 0 |
| Tesseract best | clean | 22 / 24 | 2 | 0 | 0 |
| Tesseract best | conflict | 10 / 11 | 0 | 1 | 0 |
| Tesseract best | glare | 8 / 12 | 0 | 4 | 0 |
| Tesseract best | mrz hidden | 11 / 11 | 0 | 0 | 0 |
| Tesseract best | names hidden | 9 / 9 | 0 | 0 | 0 |
| Tesseract best | non passport | 0 / 0 | 0 | 0 | 0 |
| Tesseract best | perspective | 9 / 12 | 2 | 1 | 0 |
| Tesseract best | rotated | 6 / 12 | 1 | 5 | 0 |
| qwen3-vl-2b (FP16) | blur jpeg | 0 / 12 | 0 | 12 | 0 |
| qwen3-vl-2b (FP16) | clean | 0 / 24 | 0 | 24 | 0 |
| qwen3-vl-2b (FP16) | conflict | 0 / 11 | 0 | 11 | 0 |
| qwen3-vl-2b (FP16) | glare | 0 / 12 | 0 | 12 | 0 |
| qwen3-vl-2b (FP16) | mrz hidden | 0 / 11 | 0 | 11 | 0 |
| qwen3-vl-2b (FP16) | names hidden | 0 / 9 | 0 | 9 | 0 |
| qwen3-vl-2b (FP16) | non passport | 0 / 0 | 0 | 0 | 0 |
| qwen3-vl-2b (FP16) | perspective | 0 / 12 | 0 | 12 | 0 |
| qwen3-vl-2b (FP16) | rotated | 0 / 12 | 0 | 12 | 0 |
| docvl-qwen3-2b (FP16) | blur jpeg | 0 / 12 | 0 | 12 | 0 |
| docvl-qwen3-2b (FP16) | clean | 0 / 24 | 0 | 24 | 0 |
| docvl-qwen3-2b (FP16) | conflict | 0 / 11 | 0 | 11 | 0 |
| docvl-qwen3-2b (FP16) | glare | 0 / 12 | 0 | 12 | 0 |
| docvl-qwen3-2b (FP16) | mrz hidden | 0 / 11 | 0 | 11 | 0 |
| docvl-qwen3-2b (FP16) | names hidden | 0 / 9 | 0 | 9 | 0 |
| docvl-qwen3-2b (FP16) | non passport | 0 / 0 | 0 | 0 | 0 |
| docvl-qwen3-2b (FP16) | perspective | 0 / 12 | 0 | 12 | 0 |
| docvl-qwen3-2b (FP16) | rotated | 0 / 12 | 0 | 12 | 0 |
| qwen3-vl-2b (NF4) | blur jpeg | 0 / 12 | 0 | 12 | 0 |
| qwen3-vl-2b (NF4) | clean | 0 / 24 | 0 | 24 | 0 |
| qwen3-vl-2b (NF4) | conflict | 0 / 11 | 0 | 11 | 0 |
| qwen3-vl-2b (NF4) | glare | 0 / 12 | 0 | 12 | 0 |
| qwen3-vl-2b (NF4) | mrz hidden | 0 / 11 | 0 | 11 | 0 |
| qwen3-vl-2b (NF4) | names hidden | 0 / 9 | 0 | 9 | 0 |
| qwen3-vl-2b (NF4) | non passport | 0 / 0 | 0 | 0 | 0 |
| qwen3-vl-2b (NF4) | perspective | 0 / 12 | 0 | 12 | 0 |
| qwen3-vl-2b (NF4) | rotated | 0 / 12 | 0 | 12 | 0 |

## Examples for the interview

- Tesseract fast, most correct readable fields. `samples/test-b-blur_jpeg.jpg` returned 12 correct values, missed 0 readable fields and incorrectly accepted 0 values.
- Tesseract fast, most incorrect accepted or missed visible fields. `samples/test-c-glare.png` returned 8 correct values, missed 4 readable fields and incorrectly accepted 0 values.
- Tesseract best, most correct readable fields. `samples/test-b-blur_jpeg.jpg` returned 12 correct values, missed 0 readable fields and incorrectly accepted 0 values.
- Tesseract best, most incorrect accepted or missed visible fields. `samples/test-c-rotated.png` returned 6 correct values, missed 5 readable fields and incorrectly accepted 1 values (passport number).
- qwen3-vl-2b (FP16), most correct readable fields. `samples/test-a-clean.png` returned 0 correct values, missed 12 readable fields and incorrectly accepted 0 values.
- qwen3-vl-2b (FP16), most incorrect accepted or missed visible fields. `samples/test-a-clean.png` returned 0 correct values, missed 12 readable fields and incorrectly accepted 0 values.
- docvl-qwen3-2b (FP16), most correct readable fields. `samples/test-a-clean.png` returned 0 correct values, missed 12 readable fields and incorrectly accepted 0 values.
- docvl-qwen3-2b (FP16), most incorrect accepted or missed visible fields. `samples/test-a-clean.png` returned 0 correct values, missed 12 readable fields and incorrectly accepted 0 values.
- qwen3-vl-2b (NF4), most correct readable fields. `samples/test-a-clean.png` returned 0 correct values, missed 12 readable fields and incorrectly accepted 0 values.
- qwen3-vl-2b (NF4), most incorrect accepted or missed visible fields. `samples/test-a-clean.png` returned 0 correct values, missed 12 readable fields and incorrectly accepted 0 values.

Ties in the examples use manifest order. Repeated variants are correlated. All field counts, expected values, model decisions and resource measurements appear in the input JSON files.
