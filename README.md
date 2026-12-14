# Passport Intelligence API

**15 Aralık 2026 · Korumalı demo paketi**

FastMRZ tabanlı yedi alanlı API, 80 tam sayfa fotoğrafta **459/560 doğru (%81,96), 100 boş ve bir yanlış soyad** döndürdü. 64 belgede yedi alan da doğruydu. Hazır MRZ kırpımlarıyla alınan 523/560 sonucu ayrı bir deneydir. Render servisi henüz oluşturulmadı. Yalnızca örnek belgeler kullanın.

[Tam sayfa sonuçları](results/validation80/fastmrz-release.md) · [Yerelde korumalı FastMRZ testi](docs/RELEASE_PLAN.md#rehearse-on-windows) · [Render Free kurulumu](docs/RENDER.md) · [Önceki Tesseract ölçümü](results/validation80/fullpage-api-baseline.json)

## Teknik görüşme için yedi alanlı demo

Servis, JPEG veya PNG biçimindeki bir TD3 pasaport sayfasını okur. Aşağıdaki temel yerel kurulum Tesseract 5 kullanır. Docker paketi MRZ için FastMRZ, görsel kontrol için Tesseract kullanır. `POST /v1/passports/extract` ad, soyadı, pasaport numarası, uyruk, doğum tarihi, cinsiyet ve son geçerlilik tarihini JSON olarak döndürür. Kanıt yetersizse alanı `null` bırakır.

[Görsel kaynakları ve etiketler](evaluation/README.md) · [Yedi alan için model karşılaştırması](results/seven-fields.md) · [Yapay zekâ kullanımı](docs/AI_USAGE.md)

İlk kurulum için aşağıdaki Windows komutlarını kullanın. Servis çalışırken ikinci bir PowerShell penceresinde depo kökünden şu üç isteği gönderin.

```powershell
$api = "http://127.0.0.1:8000/v1/passports/extract"
Invoke-RestMethod -Method Post -Uri $api -ContentType "image/png" -InFile "evaluation/holdout/samples/fin.png" | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri $api -ContentType "image/png" -InFile "evaluation/samples/kaya-names-hidden.png" | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri $api -ContentType "image/png" -InFile "datasets/samples/test-b-conflict.png" | ConvertTo-Json
```

**İlk istek** Finlandiya hükûmetinin yayımladığı örneği kullanır. HTTP yanıtındaki yedi değer referansla eşleşti. Tarihler pasaportun makinece okunabilir bölgesinde (MRZ) yazan `YYMMDD` biçiminde kalır. [İnternetteki kaynak](https://commons.wikimedia.org/wiki/File:FINpassportbiodatapage.png) · [Görsel](evaluation/holdout/samples/fin.png) · [Ölçülen yanıt](evaluation/holdout/results.json)

```json
{
  "given_names": "MARIA OLIVIA",
  "surname": "VIRTANEN",
  "passport_number": "XP8271602",
  "nationality": "FIN",
  "birth_date": "711221",
  "sex": "F",
  "expiry_date": "110821"
}
```

**İkinci istekte** ad ve soyad kapalıdır. İkisi de `null` döner, diğer beş alan okunur. **Üçüncü istekte** basılı pasaport numarasıyla MRZ’deki numara çelişir. Kontrol basamağı geçerli olsa bile servis numarayı boş bırakır. Ayrıntılı `POST /extract` yanıtında bu kararın gerekçesi `validation.fields.passport_number.reason` altında görülebilir.

| Yedi alanlı HTTP deneyi | Doğru / okunabilir | Doğru / dolu yanıt | Doğru null / boş beklenen |
| --- | ---: | ---: | ---: |
| 8 geliştirme görseli | 36/47 (%76,6) | 36/36 | 9/9 |
| Ayrı Finlandiya örneği | 7/7 | 7/7 | Boş alan yok |

Okunabilir 11 alan boş kaldı. Bunların yedisi, MRZ'nin tamamı kapatılmış tek bir görseldeydi. Tek Finlandiya örneği diğer ülke ve çekim koşulları hakkında genelleme yapmaya yetmez. [Geliştirme raporu](evaluation/results.json)

**Model seçimi.** Ek karşılaştırmada `/extract` üzerindeki beş yapılandırma aynı on sentetik görüntüyle sınandı. Görevdeki yedi alanla sınırlı sayımda Tesseract fast 60 okunabilir değerin 50’sini, best 49’unu doğru çıkardı. Fast dört ad veya soyad değerinde aksan kaybetti. Üç görsel-dil modeli denemesinde doğrulama kurallarını geçen değer çıkmadı. Demoda, işlemci üzerinde çalışan ve bu deneyde daha kısa yanıt süresi veren Tesseract fast kullanıldı. Bu karşılaştırma tam yıllı tarihleri değerlendirir ve ayrı bir veri kümesi kullanır. [Alan bazında sonuçlar](results/seven-fields.md) · [Süreler ve 12 alanlı rapor](results/comparison.md)

**Yapay zekâ katkısı.** Çalışma sırasında karakterleri önceden eğitilmiş Tesseract okur. Codex, model araştırması, uygulama kodu, test verileri, ölçümler, belgeler ve sunumun hazırlanmasında kapsamlı rol aldı. [Katkıların dökümü](docs/AI_USAGE.md)

## API reference

A local FastAPI service reads an upright TD3 passport page from a JPEG or PNG. It returns each supported value together with the evidence used to accept it. An unreadable field, a conflicting reading or a date with an unresolved century returns `null`. The default configuration uses Tesseract’s English LSTM on a CPU. A GPU is optional.

## Run the interview demo on Windows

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

On the clean fictional worksheet, all twelve outputs matched the annotation in a real loopback HTTP request. Both MRZ lines and all five checks were available. On the second image, both printed birth and expiry dates contain only two year digits, so the normalized dates are null. The validation object explains those decisions field by field. [Full measured response](results/demo-response.json) · [TD3 decision rules](docs/RELIABILITY.md)

## Endpoints

| Route | Contract |
| --- | --- |
| `GET /health` | Process liveness and default model. Model loading happens on first use. |
| `GET /models` | Configuration IDs, enabled and resident state, base and adapter revisions, device and precision policy. |
| `POST /extract?model=tesseract-td3` | Single multipart file named `file`. Returns document type, status, eleven data fields (including the two MRZ lines), evidence, model identity and processing time. |
| `POST /v1/passports/extract` | Raw image body. Returns seven fields and six-digit MRZ dates. A conflicting labeled visual reading vetoes the corresponding value. |

Default limits are 8 MiB per image and 16 million pixels. Upload errors return 413 (size), 415 (media type) or 422 (invalid file, form or selection). Unavailable inference returns 503. A readable image with insufficient passport evidence returns 200 with null fields. Processing times include waiting for the model lock, initialization when needed, image decoding and inference. The benchmark also records full request duration.

The API keeps uploads in memory, supplies Tesseract through standard input, discards raw generations and sends a `no-store` response header. Model weights must already be local before the VLM endpoint runs. Benchmarks explicitly save predictions for the bundled fictional documents. Use a local bind address for the interview. The service has no authentication or document retention subsystem.

## Evaluate and test

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
.\.venv\Scripts\python -m benchmarks.evaluate --model tesseract-td3 --split test --output results/repeat-test.json
.\.venv\Scripts\python -m pip install -r requirements-report.txt
.\.venv\Scripts\python -m benchmarks.reporting results/repeat-test.json --output-dir results/repeat
```

To regenerate the [seven-field table](results/seven-fields.md) from all five saved runs, use the same reporting environment. This reads existing responses and does not require a GPU.

```powershell
.\.venv\Scripts\python -m benchmarks.reporting results/tesseract-test.json results/tesseract-best-test.json results/vlm/qwen2b-fp16-test.json results/vlm/docvl2b-fp16-test.json results/vlm/qwen2b-nf4-test.json --output-dir results/repeat-comparison
```

The locked default OCR reader returned 92 values on ten test images from four fictional source groups. **88/92 returned values were correct (95.7% precision)** and **88/103 readable fields were recovered (85.4% recall)**. All 17 unavailable fields received null. Eleven readable fields also received null, and four accepted name readings lost diacritics. Four of the ten responses matched the entire annotation. Variants of the same identity make these observations dependent. [Measured report](results/tesseract-test.json) · [Scoring definitions](docs/BENCHMARK_METHODOLOGY.md) · [Dataset, splits and rights](datasets/README.md)

The three GPU endpoints completed the same held-out split on the RTX 4060. None accepted a field under the frozen policy. For the base model, NF4 reduced peak PyTorch allocation from 4,523 to 2,051 MiB. Median latency was 233 seconds at FP16 and 252 seconds at NF4. The document adapter took 252 seconds at FP16. These are single-machine, one-request-per-image measurements. The Qwen 8B size comparison and hosted Colab execution remain untested. The notebook includes a reproducible size comparison for a larger GPU. [Five-configuration comparison](results/comparison.md) · [Model comparison notebook](notebooks/02_model_comparison.ipynb)

A development image explains one VLM abstention. The 2B base transcribed all ten printed identity fields exactly on its first pass. On the second pass it wrapped the MRZ in Markdown and returned a 42-character first line. TD3 requires 44 characters per line. The endpoint therefore withheld the response. This single diagnostic motivates testing field-level corroboration before deploying a VLM. [Recorded development diagnostic](results/vlm/dev-a-qwen2b-diagnostic.json)

On the two original official German specimen layouts, Tesseract fast returned 12 of 24 readable fields, all correct. Both pages depict the same fictional person. This result qualifies the much higher coverage on synthetic worksheets. [Official-specimen regression](results/tesseract-specimens.json)

The earlier repository includes a seven-field experiment with German and Finnish public specimens and synthetic documents. Its different schema, images and short dates make its accuracy figures unsuitable for pooling with these results. [Historical benchmark and source attribution](evaluation/README.md)

## Model experiments

The model audit covers all nine proposed Hugging Face repositories. The comparison uses a compact and a larger Qwen3-VL, plus a document-tuned LoRA applied to the **same pinned 2B base**. All three use identical prompts and grounding rules. The VLM path requires two matching MRZ transcriptions and only accepts corroborated visual refinements of fields found in the parsed MRZ. This limits coverage on pages with an obscured MRZ and on visual-only fields. [Model audit](docs/MODEL_RESEARCH.md) · [Architecture](docs/ARCHITECTURE.md)

Set shell variables from [.env.example](.env.example) before launching the service. VLMs are opt-in. The following setup uses a separate Python 3.11 environment, NVIDIA CUDA wheels and the ignored project cache. Activating both OCR and one VLM permits explicit selection via the model query parameter. Pinning the adapter and base separately prevents ambiguity over merged weights. [PyTorch wheel matrix](https://pytorch.org/get-started/previous-versions/) · [Qwen3-VL implementation](https://huggingface.co/docs/transformers/v4.57.3/en/model_doc/qwen3_vl)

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

`docvl-qwen3-2b` additionally downloads the small PEFT adapter. `qwen3-vl-8b` is intended for a larger GPU. `nf4` enables bitsandbytes 4-bit inference on CUDA, while `cpu` with `fp32` uses CPU inference where sufficient RAM is available. The default OCR installation needs neither torch nor downloaded VLM weights. The three notebooks use the same API and benchmark code in Colab. [Colab instructions](docs/COLAB.md)

## Interview materials

- [Implementation and environment record](docs/DEVELOPMENT_LOG.md)
- [AI-assisted development disclosure](docs/AI_USAGE.md)
- [Model and hardware comparison](results/comparison.md)

