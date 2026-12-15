# Local Tesseract and vision-language experiments

These instructions reproduce the earlier experiments on the bundled specimens. The current [FastMRZ demo](../README.md) and [external evaluation](../results/external500/README.md) use a separate setup. Start a fresh PowerShell session in the repository root so model overrides from other experiments do not carry over.

## Local Tesseract service

Install Tesseract 5 with its English language data. The reader finds it on PATH or at the standard Windows installation path. Set `TESSERACT_CMD` for another location. Python 3.13 was used for the CPU service. Run from the repository root. [Tesseract installation guide](https://tesseract-ocr.github.io/tessdoc/Installation.html)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m uvicorn passport_reader.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

In a second PowerShell window, submit the checked-in fictional example. The same form is available at [Swagger UI](http://127.0.0.1:8000/docs).

```powershell
curl.exe --fail-with-body http://127.0.0.1:8000/health
curl.exe --fail-with-body http://127.0.0.1:8000/models
curl.exe --fail-with-body -F "file=@datasets/samples/dev-a-clean.png;type=image/png" http://127.0.0.1:8000/extract
curl.exe --fail-with-body -F "file=@evaluation/samples/kaya.png;type=image/png" http://127.0.0.1:8000/extract
```

On the clean fictional worksheet, all twelve outputs matched the annotation in a real loopback HTTP request. Both MRZ lines and all five checks were available. On the second image, both printed birth and expiry dates contain only two year digits, so the normalized dates are null. The validation object explains those decisions field by field. [Full measured response](../results/demo-response.json) · [TD3 decision rules](../docs/RELIABILITY.md)

Stop the server before running the next commands in the same environment.

## Evaluate and test

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
.\.venv\Scripts\python -m benchmarks.evaluate --model tesseract-td3 --split test --output results/repeat-test.json
.\.venv\Scripts\python -m pip install -r requirements-report.txt
.\.venv\Scripts\python -m benchmarks.reporting results/repeat-test.json --output-dir results/repeat
```

To regenerate the [seven-field table](../results/seven-fields.md) from all five saved runs, use the same reporting environment. This reads existing responses and does not require a GPU.

```powershell
.\.venv\Scripts\python -m benchmarks.reporting results/tesseract-test.json results/tesseract-best-test.json results/vlm/qwen2b-fp16-test.json results/vlm/docvl2b-fp16-test.json results/vlm/qwen2b-nf4-test.json --output-dir results/repeat-comparison
```

The Tesseract reader returned 92 values on ten test images from four fictional source groups. **88/92 returned values were correct (95.7% precision)** and **88/103 readable fields were recovered (85.4% recall)**. All 17 unavailable fields received null. Eleven readable fields also received null, and four accepted name readings lost diacritics. Four of the ten responses matched the entire annotation. Variants of the same identity make these observations dependent. [Measured report](../results/tesseract-test.json) · [Scoring definitions](../docs/BENCHMARK_METHODOLOGY.md) · [Dataset, splits and rights](../datasets/README.md)

The three GPU endpoints completed the same held-out split on the RTX 4060. None accepted a field under the frozen policy. For the base model, NF4 reduced peak PyTorch allocation from 4,523 to 2,051 MiB. Median latency was 233 seconds at FP16 and 252 seconds at NF4. The document adapter took 252 seconds at FP16. These are single-machine, one-request-per-image measurements. The Qwen 8B size comparison and hosted Colab execution remain untested. The notebook includes a reproducible size comparison for a larger GPU. [Five-configuration comparison](../results/comparison.md) · [Model comparison notebook](../notebooks/02_model_comparison.ipynb)

A development image explains one VLM abstention. The 2B base transcribed all ten printed identity fields exactly on its first pass. On the second pass it wrapped the MRZ in Markdown and returned a 42-character first line. TD3 requires 44 characters per line. The endpoint therefore withheld the response. This single diagnostic motivates testing field-level corroboration before deploying a VLM. [Recorded development diagnostic](../results/vlm/dev-a-qwen2b-diagnostic.json)

On the two original official German specimen layouts, Tesseract fast returned 12 of 24 readable fields, all correct. Both pages depict the same fictional person. This result qualifies the much higher coverage on synthetic worksheets. [Official-specimen regression](../results/tesseract-specimens.json)

The repository also includes a seven-field experiment with German and Finnish public specimens and synthetic documents. Its different schema, images and short dates make its accuracy figures unsuitable for pooling with these results. [Historical benchmark and source attribution](../evaluation/README.md)

## Model experiments

The model audit covers all nine proposed Hugging Face repositories. The comparison uses a compact and a larger Qwen3-VL, plus a document-tuned LoRA applied to the **same pinned 2B base**. All three use identical prompts and grounding rules. The VLM path requires two matching MRZ transcriptions and only accepts corroborated visual refinements of fields found in the parsed MRZ. This limits coverage on pages with an obscured MRZ and on visual-only fields. [Model audit](../docs/MODEL_RESEARCH.md) · [Architecture](../docs/ARCHITECTURE.md)

Set shell variables from [.env.example](../.env.example) before launching the service. VLMs are opt-in. The following setup uses a separate Python 3.11 environment, NVIDIA CUDA wheels and the ignored project cache. Activating both OCR and one VLM permits explicit selection via the model query parameter. Pinning the adapter and base separately prevents ambiguity over merged weights. [PyTorch wheel matrix](https://pytorch.org/get-started/previous-versions/) · [Qwen3-VL implementation](https://huggingface.co/docs/transformers/v4.57.3/en/model_doc/qwen3_vl)

```powershell
py -3.11 -m venv .venv-vlm
.\.venv-vlm\Scripts\python -m pip install torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cu128
.\.venv-vlm\Scripts\python -m pip install -r requirements-vlm.txt
$env:HF_HOME = Join-Path $PWD.Path '.model-cache'
.\.venv-vlm\Scripts\python -m scripts.fetch_model qwen3-vl-2b
$env:PASSPORT_MODELS = 'tesseract-td3,qwen3-vl-2b'
$env:PASSPORT_DEVICE = 'cuda'
$env:PASSPORT_PRECISION = 'fp16'
```

### Windows checkpoint loading

On this 16 GB Windows host, CUDA tensor arithmetic succeeded but the default loader hit Windows error 1455 when mapping the single 4.26 GB base checkpoint. With limited system commit headroom, use the following after fetching either 2B configuration and before launching its benchmark. The command needs roughly 4.3 GB of additional disk space. It checks the upstream LFS digest, copies contiguous tensor payloads into smaller safetensors files, and verifies each saved payload and header. Precision and tensor values are preserved. Reuse the resulting directory for both the base and its adapter.

```powershell
.\.venv-vlm\Scripts\python -m scripts.shard_checkpoint
$env:PASSPORT_SHARD_DIR = Join-Path $PWD.Path '.model-cache/qwen2b-sharded'
```

Run a validation benchmark with the selected settings.

```powershell
.\.venv-vlm\Scripts\python -m benchmarks.evaluate --model qwen3-vl-2b --split validation --output results/qwen2b-fp16-validation.json
```

`docvl-qwen3-2b` additionally downloads the small PEFT adapter. `qwen3-vl-8b` is intended for a larger GPU. `nf4` enables bitsandbytes 4-bit inference on CUDA, while `cpu` with `fp32` uses CPU inference where sufficient RAM is available. The default OCR installation needs neither torch nor downloaded VLM weights. The three notebooks use the same API and benchmark code in Colab. [Colab instructions](../docs/COLAB.md)
