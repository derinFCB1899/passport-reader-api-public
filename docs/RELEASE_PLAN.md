# Release decision · 15 December 2026

The [frozen MIDV-500 evaluation](../results/external500/README.md) on 10 new passports reached 76.25% field accuracy across 80 primary captures and 64.86% across all 100 captures. The external test did not meet the 90% goal. Retain the specimen-only demo scope.

The [perspective follow-up](../results/geometry/README.md) reached 90.60% field accuracy on a replay. [Partial reads under glare](../results/glare/README.md) raised this to 92.14%, with 268 of 298 documents fully correct. The previously held-out images now form part of the development data. The release decision remains unchanged.

**Keep real documents out of this demo.** The [Render Free package](RENDER.md) runs FastMRZ with automatic localization. The [held-out test](../results/holdout298/README.md) followed [validation](../results/validation80/fastmrz-retry.md). Field accuracy on the 298 test documents was 85.23%, below the proposed 90% threshold. Use a new independent split for future releases.

## What changed

Reviewed [103a9c4 through 4e5c3f2](https://github.com/derinFCB1899/passport-reader-api-public/compare/103a9c4...4e5c3f2) on `main`. The three commits were recorded on 14 December in Istanbul. The remote and local tips matched at review time. There was no later commit dated 15 December.

| Commit | Istanbul time | Scope |
| --- | --- | --- |
| 36142ad | 23:32 | Eight additional OCR readers, paired pilot, uncertainty and review analysis |
| 9a642ac | 23:50 | Two finalists and one frozen combination rule on 80 validation identities |
| 4e5c3f2 | 23:57 | Model selection, preprocessing and dataset evidence |

The 71-file change left the running Tesseract implementation unchanged. Review work in this checkout subsequently added staging controls, report checks and full-page measurements.

## What the numbers mean

The 80 validation identities come from four countries in [MIDV-2020](https://zenodo.org/records/18786808). All have seven labeled MRZ fields. Templates and phone photographs are paired. All 398 eligible identities have distinct reference MRZs across pilot, validation and final splits. Two source records had incomplete labels. Ground truth describes printed content, even when glare makes it hard to read. The results cannot establish a hallucination rate on deliberately hidden fields.

| Input and route | Correct | Wrong | Null | All seven correct | HTTP exceptions |
| --- | ---: | ---: | ---: | ---: | --- |
| Supplied photo crops, FastMRZ | 523 | 0 | 37 | 73/80 | n/a |
| Supplied photo crops, PP-OCRv6 Medium | 508 | 0 | 52 | 67/80 | n/a |
| Supplied photo crops, combined rule | 523 | 0 | 37 | 73/80 | n/a |
| Original JPEG, Tesseract `/v1/passports/extract` | 0 | 0 | 553 | 0/80 | 1 × 413 |
| Original JPEG, Tesseract `/extract` | 0 | 0 | 539 | 0/80 | 1 × 413, 2 × 503 |

The [cropped study](../results/validation80/summary.csv) used annotated corners, perspective correction, annotated line regions and a research parser. FastMRZ recovered 93.39% of expected fields with a country-stratified document bootstrap interval of 88.04–97.86%. It tied the combination. The 15 unilateral accepts include 12 name fields. There were zero nonempty disagreements in validation, so conflict detection effectiveness remains unknown. The [preprocessing study](../results/preprocessing.md) gives no basis for a blanket contrast or resizing change.

The [API baseline](../results/validation80/fullpage-api-baseline.json) used the original branch service and packages on Windows with Tesseract 5.4.0. It passed original JPEG bytes to FastAPI TestClient with no input hints. Only 200 responses contribute fields. Null counts equal 7 × the number of successful HTTP responses. All 80 attempts count toward document success and latency. Precision is undefined with zero returned fields. ISO dates are compared on printed YYMMDD digits only. Case and spaces remain exact. Five additional fields of the extended response are outside this comparison. The numbers do not isolate a model effect.

Baseline median / nearest-rank p95 was 423 / 977 ms for raw uploads and 3,280 / 12,149 ms for multipart uploads. These are single sequential runs in process, including HTTP handling, on a shared workstation. They exclude network, gateway and concurrent traffic. Startup probing and package updates came later. Re-run the full benchmark on the release build before comparing latency.

The [revised stack diagnostic](../results/validation80/fullpage-grid.json) has the same ordered JPEG digest. One image exceeds 8 MiB. Of the other 79, 78 yielded zero candidate rows in both contrast views and one yielded two rows in one view and one in the other. **Zero images reached the two-row requirement in both views.** This establishes an upstream failure in the MRZ path. It does not diagnose the two earlier 503s or prove that every visual label was absent.

## Standards

1. **Clean installation.** The documented dev install omitted NumPy required by two study test modules. Added a direct pin and verified the suite in a new environment.
2. **Reproducibility.** Pilot analysis trusted cached field values and did not check the page model version. It now re-parses raw lines and checks page weights, revision, runtime and device. Historical MRZ runs still lack complete weight provenance. Never infer it from a filename.
3. **Counting.** A document with seven wrong values was counted as empty. The counter now checks every field for absence. A regression test covers 140 incorrect fields. Existing published totals did not change.
4. **Possible duplication.** The two Levenshtein implementations now use one function, including the regenerated standalone notebooks.
5. **Possible duplication.** The review decision and its audit now use the same disagreement predicate.

## Spec

1. **Acceptance evidence.** The research parser can retain individual fields when a composite check fails. Six values across three FastMRZ photographs were retained this way. The combined policy can also accept names from one reader. Keep both experimental rules outside the service. Require the [evidence policy](RELIABILITY.md) for the extended endpoint.
2. **End-to-end comparison.** FastMRZ with automatic localization was evaluated on the 298 test identities. A common blind comparison of the finalists remains open.
3. **Environment records.** Added [validation dependencies](../requirements-validation.txt) and runtime metadata for future runs. Validated dependency resolution for Python 3.11. The older records cannot supply missing runtime details retroactively.
4. **Report consistency.** The validation PDF generator now reads agreement, review and glare counts from CSVs. The new generator rendered two pages in memory. The original published PDF remains a historical artifact.

**Review totals** — Standards 5, most consequential risk is mixing incompatible runs. Spec 4, most consequential risk is returning insufficiently supported identity values.

## Release gates and rollback

The following are proposed acceptance criteria for the team to ratify before final evaluation.

| Order and owner | Work | Evidence required to proceed |
| --- | --- | --- |
| 1 · ML | On the 20 pilot identities compare automatic page detection plus rectification with direct MRZ localization. Use image pixels only. Reject ambiguous regions. | Score two-row localization against annotations after inference. Record failures by lighting, glare, angle and country. Preserve the old baseline. |
| 2 · ML and API | Feed the same detected regions separately to FastMRZ and Medium. Apply identical TD3 checks and visual vetoes. Compare the combined configuration only if justified. | On the 80 validation photos, report coverage, accepted precision, complete documents and errors separately. Require zero incorrect number/date accepts, no filled obscured fields and no accepted negative controls. Proposed minimum of 90% correct fields over all 560 including rejected uploads. |
| 3 · API and operations | Diagnose 503s using aggregate reason codes for process failure and timeout. Decide whether clients must downsize files above 8 MiB. Test sustained uploads, timeouts, cancellation, oversized requests and malformed bodies. | Repeat on target hardware. Require no unexplained 5xx within the agreed load, a documented latency budget and bounded memory. Treat overload 503s separately. Confirm the edge enforces TLS, authentication, limits and no request body retention. |
| 4 · Evaluation lead | Freeze code, model hashes, input policy, thresholds, supported fields, scoring and hardware. Compare both finalists on a fresh test set. | Signed results including false accepts, abstentions, uncertainty, per-country outcomes, latency and memory. Do not tune on the test split. |
| 5 · Service owner | Review data handling, licensing and access with the responsible team. Use a private gateway and a named deployment target. Rehearse rollback on specimens. | Human approval of the target and release. Enable a limited rollout with manual review and an immediate stop control. |

Stop intake on suspected data retention, unauthorized access, unexpected critical false acceptance or sustained failures. Remove the candidate from routing, rotate exposed credentials and restore only an approved build. If none exists, keep the service closed and route to manual entry. Recheck readiness, negative controls and the conflict specimen before reopening. Collect counts and durations only. Exclude images, OCR text, secrets, filenames and request bodies from logs and traces.

## Rehearse on Windows

Install Tesseract 5 with English data as described in the [README](../README.md). In a clean PowerShell 7.2+ shell at repository root, create a disposable FastMRZ test environment. The container only needs the runtime dependencies in `requirements-fastmrz.txt`.

```powershell
py -3.13 -m venv .venv-release
.\.venv-release\Scripts\python -m pip install -r requirements-dev.txt -r requirements-fastmrz.txt
.\.venv-release\Scripts\python -m unittest discover -s tests -q
$env:PASSPORT_ENV = "production"
$env:PASSPORT_DEFAULT_MODEL = "fastmrz-td3"
$env:PASSPORT_MODELS = "fastmrz-td3"
$env:PASSPORT_MAX_BYTES = "10485760"
$env:OMP_THREAD_LIMIT = "1"
$env:PASSPORT_DEMO_URL = "http://127.0.0.1:8000"
$env:PASSPORT_API_KEY = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(40))
$worker = Start-Process -FilePath ".\.venv-release\Scripts\python.exe" -ArgumentList "-m","scripts.serve" -PassThru -WindowStyle Hidden
try {
    for ($i = 0; $i -lt 60 -and -not $worker.HasExited; $i++) {
        try { Invoke-RestMethod "$env:PASSPORT_DEMO_URL/ready" -TimeoutSec 2 | Out-Null; break }
        catch { Start-Sleep -Seconds 1 }
    }
    if ($worker.HasExited) { throw "Startup failed" }
    .\.venv-release\Scripts\python -m scripts.check_staging
    if ($LASTEXITCODE -ne 0) { throw "Staging checks failed" }
    # Optional full-page study before stopping the worker (MIDV download, see below)
    # .\.venv-release\Scripts\python -m benchmarks.fullpage_validation --loopback --output private/recheck-fast.json
} finally {
    if (-not $worker.HasExited) { Stop-Process -InputObject $worker }
    Remove-Item Env:PASSPORT_API_KEY
    Remove-Item Env:PASSPORT_ENV,Env:PASSPORT_DEFAULT_MODEL,Env:PASSPORT_MODELS,Env:PASSPORT_MAX_BYTES,Env:OMP_THREAD_LIMIT,Env:PASSPORT_DEMO_URL
}
```

The server binds to 127.0.0.1:8000. Use a managed random secret for a persistent installation. Production mode allows a single reader (FastMRZ or Tesseract), hides interactive docs, disables Uvicorn access logs through the launcher and requires a bearer token for the model catalog and both upload routes. A configured key also protects local routes. Without a key local mode remains open for the existing demo. Never expose local mode on a public interface.

`GET /health` reports liveness. `GET /ready` reports the cached outcome of a blank-image startup check for the selected reader. Restart after fixing an unavailable engine. A single worker defaults to one in-flight upload before decoding, shared by both routes. Excess requests return 503 with Retry-After. A private gateway must still bound slow uploads and request rates.

## Reproduce the diagnostics

In local mode run the following at the repository root. The first invocation may download the public MIDV template archive and selected image ranges. The template digest is verified. Partial photo ranges have header and size checks plus an ordered run digest, without full archive verification. Use a separately verified full archive for final evaluation.

```powershell
.\.venv-release\Scripts\python -m benchmarks.fullpage_validation --grid-only
.\.venv-release\Scripts\python -m benchmarks.fullpage_validation --output private/recheck.json
```

The second command saves aggregates before returning a failure exit code if any HTTP request failed. Use a new filename for each run. The original 8 MiB policy will reject one of these 80 uploads. A successful HTTP run alone does not imply satisfactory extraction.

All evaluation traffic stayed on the local workstation. No public deployment or cloud inference was performed.
