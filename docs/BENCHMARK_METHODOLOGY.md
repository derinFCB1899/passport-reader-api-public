# Benchmark protocol

Run from the repository root after installing the development dependencies and the chosen backend.

```console
python -m benchmarks.evaluate --model tesseract-td3 --split validation --output results/tesseract-validation.json
python -m benchmarks.evaluate --model tesseract-td3 --split test --output results/tesseract-test.json
python -m benchmarks.reporting results/tesseract-test.json --output-dir results
```

Set `PASSPORT_MODELS` to include the model under test and the default configuration before starting Python. Use one fresh process per configuration. All models receive identical uploaded bytes through multipart `POST /extract` via an in-process ASGI client. That measures the full request contract, including decoding, inference, reliability rules and serialization. It excludes socket transfer and file-read time. Cold startup includes weight loading on the first request. Each image is submitted once per run in manifest order. Use repeated, warmed runs for timing claims about small differences.

### Reproduce both OCR weight configurations

The installed English file matched Git blob `bbef4675053b5b468cdb477053e28b1c698ba08e` in the official fast weights repository. Its SHA-256 is `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`. The second configuration uses English best weights with SHA-256 `8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba`. Tesseract reports the fast model as a smaller, integerized LSTM and best as floating-point. This comparison changes network and representation together. [Pinned fast weights](https://github.com/tesseract-ocr/tessdata_fast/tree/87416418657359cb625c412a48b6e1d6d41c29bd) · [Pinned best weights](https://github.com/tesseract-ocr/tessdata_best/tree/e12c65a915945e4c28e237a9b52bc4a8f39a0cec) · [Official comparison](https://tesseract-ocr.github.io/tessdoc/Data-Files.html)

Start with the two fast invocations above before setting `TESSDATA_PREFIX`. On Windows with the standard Tesseract installation, run these commands in a new PowerShell session for the alternative weights. The `tsv` configuration is required for word coordinates. Both runs use the same frozen reader. Restart Python after changing the weights.

```powershell
New-Item -ItemType Directory -Force .model-cache/tessdata-best/configs | Out-Null
Copy-Item 'C:/Program Files/Tesseract-OCR/tessdata/configs/tsv' .model-cache/tessdata-best/configs/tsv
Invoke-WebRequest 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/e12c65a915945e4c28e237a9b52bc4a8f39a0cec/eng.traineddata' -OutFile .model-cache/tessdata-best/eng.traineddata
$weightHash = (Get-FileHash .model-cache/tessdata-best/eng.traineddata -Algorithm SHA256).Hash
if ($weightHash -ne '8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba') { throw 'Weight hash mismatch' }
$env:TESSDATA_PREFIX = (Resolve-Path .model-cache/tessdata-best).Path
python -m benchmarks.evaluate --split validation --output results/tesseract-best-validation.json
python -m benchmarks.evaluate --split test --output results/tesseract-best-test.json
python -m benchmarks.reporting results/tesseract-test.json results/tesseract-best-test.json --output-dir results
```

Each run records the full manifest hash, image digests, source-file hashes, resolved model identity, software inventory, hardware, inference settings, outputs, evidence sources and per-field outcomes. The manifest loader rejects changed bytes, missing labels, cross-split identity groups and byte-identical files across splits. Only run this reporting command on appropriately licensed, nonpersonal fixtures. The benchmark records labels and predictions for review. The service itself has different retention behavior.

## Scoring

There are twelve decisions per image. Each VIZ field, document type and the entire two-line MRZ each get one vote. A non-null expected value is eligible. An unavailable (absent, obscured or conflicting) value has a null label. Normalization for names, place and document type applies Unicode NFC, case-folding and whitespace collapse. Diacritics stay significant. Dates and identifiers must match exactly, including leading zeros. Raw MRZ requires both complete lines in order, including filler characters. No nationality alias conversion or century inference earns credit.

| Metric | Numerator / denominator |
| --- | --- |
| Field exact / normalized exact match | Strict / normalized correct non-null predictions divided by eligible fields |
| Precision (selective accuracy) | Normalized correct non-null predictions divided by all non-null predictions, including fills on unavailable fields |
| Recall | Normalized correct non-null predictions divided by eligible fields |
| F1 | Twice the count of normalized correct non-null predictions divided by (returned values + eligible fields) |
| Coverage | Non-null predictions for eligible fields divided by eligible fields, including wrong values |
| Abstention rate | Null predictions divided by all field decisions, including appropriate abstentions |
| False acceptance rate | Wrong non-null predictions plus unavailable fields filled, divided by all decisions. One minus precision gives the error fraction among accepted values. |
| Hallucination proxy | Fills on explicitly unavailable fields divided by unavailable fields. This includes fills on a conflicting field and cannot detect every unsupported assertion that happens to match a label. |
| Document accuracy | Images with all twelve fields normalized-correct or appropriately null divided by all images, including negative controls |

Counts aggregate by field, condition and unavailability reason. A zero denominator produces JSON `null`. The report separates misses, incorrect values and appropriate abstentions. Insufficient evidence for a genuinely visible field is a miss. Both-zones-only replay keeps an existing value when the final response recorded both the visual zone and MRZ as support. It shows a second operating point using the same observed outputs. It cannot estimate the causal benefit of MRZ validation. Calibration or threshold selection belongs on validation, with fresh held-out identities for subsequent evaluation. The report publishes both operating points without selecting a cutoff using test labels.

### Evidence ablation

Run `python -m benchmarks.ablation --output results/validation-ablation.json` with the default fast weights. It reads each validation image once using the production adapter, then runs the production resolver three times on those fixed observations. The visual-only pass receives the two visual transcriptions. The MRZ-only pass receives the agreed MRZ characters and checksum results. The combined pass receives all evidence. This isolates source availability while holding pixels, OCR observations and downstream rules constant. Score each policy using the same twelve-field labels. The policy comparison measures neither latency nor document authenticity. A conflict between two individually legible zones has a null ground truth even when one zone has a valid check digit.

| Available source | Correct / eligible | Unsupported fills / unavailable | Number on conflict case |
| --- | ---: | ---: | --- |
| Visual text only | 36 / 44 | 1 / 16 | `XX1234567` |
| MRZ only | 23 / 44 | 1 / 16 | `ZF3729645` |
| Both zones | 38 / 44 | 0 / 16 | `null` |

The combined pass reproduced the validation API totals. It suppressed one conflicting number and recovered two more eligible values than visual-only extraction across these five cases. One constructed conflict is insufficient to establish a population-wide reduction in false acceptances. [Full ablation observations and outcomes](../results/validation-ablation.json)

## Memory and latency

Report median request and API processing milliseconds, first-request latency and the median after the first request. Process-tree resident set size (RSS) includes the Python process and OCR children, sampled about every 50 ms. Sampling can miss short peaks and summing RSS can double-count shared pages. CUDA experiments record peak PyTorch allocated device memory from before the first request. This excludes the CUDA context and non-PyTorch allocations. CPU runs have a null CUDA measurement. List the device, precision, and host alongside results. Use the same manifest and hardware for direct latency and resource comparisons.

## Experimental interpretation

Compare the small and large base models at the same precision for size, the tuned model and its documented parent for tuning, and one pinned model on the same GPU under each precision for quantization. Compare OCR and VLM endpoints on exactly the same images and field contract. The report generator checks split and manifest compatibility across supplied runs and labels the machine used by each configuration. Unknown, incomplete or failed runs supply no numerical baseline.

The legacy seven-field HTTP measurements use YYMMDD and a different reference set. Keep their scores separate from the twelve-field study. Group-level differences in this small synthetic corpus can arise from text content or shared source identity as well as the perturbation. Generalization to identity documents from real capture devices requires a larger independently annotated set. [Dataset and rights review](../datasets/README.md) · [Historical results](../evaluation/results.json)

## Repeat the laptop VLM comparison

Use the isolated Windows GPU environment and sharded 2B setup in the README. Run each configuration in a fresh process. The first pair changes only the document adapter. The second pair changes only the base model precision and its quantization implementation. Use a different result directory when repeating a published run.

```powershell
$env:HF_HOME = Join-Path $PWD.Path '.model-cache'
.\.venv-vlm\Scripts\python -m scripts.fetch_model docvl-qwen3-2b
$env:HF_HUB_OFFLINE = '1'
$env:PASSPORT_SHARD_DIR = Join-Path $PWD.Path '.model-cache/qwen2b-sharded'
$env:PASSPORT_MODELS = 'tesseract-td3,qwen3-vl-2b,docvl-qwen3-2b'
$env:PASSPORT_DEVICE = 'cuda'
$env:PASSPORT_PRECISION = 'fp16'
.\.venv-vlm\Scripts\python -m benchmarks.evaluate --model qwen3-vl-2b --split test --output results/repeat/qwen2b-fp16.json
.\.venv-vlm\Scripts\python -m benchmarks.evaluate --model docvl-qwen3-2b --split test --output results/repeat/docvl2b-fp16.json
$env:PASSPORT_PRECISION = 'nf4'
.\.venv-vlm\Scripts\python -m benchmarks.evaluate --model qwen3-vl-2b --split test --output results/repeat/qwen2b-nf4.json
```

The VLM endpoint requires matching complete MRZ transcriptions before considering visual values. Its output metrics measure this policy together with the selected model. An all-null response alone cannot establish what the raw model transcribed. The diagnostic script uses a fixed fictional development image to inspect JSON structure, MRZ line lengths and verbatim field matches before acceptance. Use it separately from the held-out test. [VLM adapter](../passport_reader/vlm.py) · [Development diagnostic](../scripts/inspect_vlm.py)

The FP16 base diagnostic on the clean development worksheet found ten verbatim identity-field matches in the full-page reply. The second, MRZ-only reply used Markdown fencing and contained lines of 42 and 44 characters. Even after inspecting the text inside the fence, the zone length failed the contract. The endpoint had no two-view MRZ agreement and withheld all fields. This identifies one failure mechanism on development data. The held-out run did not save raw generations.

```powershell
$env:PASSPORT_PRECISION = 'fp16'
.\.venv-vlm\Scripts\python -m scripts.inspect_vlm --model qwen3-vl-2b --output results/repeat/development-diagnostic.json
```

[Recorded diagnostic](../results/vlm/dev-a-qwen2b-diagnostic.json)
