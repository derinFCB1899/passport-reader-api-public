# Local phone upload regression · 15 December 2026

The [aggregate run](demo-phone.json) exercised the FastMRZ demo route at revision f1e5b6d with the original 80 validation JPEGs. This is a local process test using FastAPI TestClient. It includes image decoding, automatic localization, recognition, visual checks and JSON generation. It excludes the browser, the network and the Render proxy. Only the isolated test process raised the anonymous rate budget to 80. All original photo bytes were passed to the reader without labels or crop coordinates. The ordered input digest matches the baseline. No final-test photos were used.

All 80 requests returned HTTP 200. 74 had all seven fields correct, three had no accepted fields and one contained an incorrect surname. Of 560 reference fields, 534 were correct (95.36%), 25 were null and one was wrong. Precision among 535 returned values was 99.81%. Date scoring compares only the six MRZ digits after reversing the display order, so it does not validate the century. Median latency was 2.26 s, p95 was 5.92 s.

The separate embedded-browser check used a large JPEG specimen against the local Uvicorn server and returned seven populated fields. The actual iOS headers were unavailable. Native HEIC conversion depends on browser decoding support. This evaluation does not demonstrate reliability on real passports.

To repeat, install Tesseract with English data and both requirements-dev.txt and requirements-fastmrz.txt. Start a fresh PowerShell at the project root.

```powershell
$env:PASSPORT_DEFAULT_MODEL = "fastmrz-td3"
$env:PASSPORT_MODELS = "fastmrz-td3"
$env:PASSPORT_MAX_BYTES = "10485760"
$env:PASSPORT_ENV = "production"
$env:PASSPORT_API_KEY = python -c "import secrets; print(secrets.token_urlsafe(40))"
$env:OMP_THREAD_LIMIT = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OPENCV_FOR_THREADS_NUM = "1"
python -m benchmarks.fullpage_validation --demo-only --output private/demo-recheck.json
```
