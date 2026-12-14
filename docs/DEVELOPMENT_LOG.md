# Development record

## 11 December 2026

The starting directory was the existing Git checkout for `derinFCB1899/passport-reader-api-public`. Both the local base and GitHub's advertised main referred to `8b0a4b6f5368af1434e85de1032e92d55166be8f`. It already contained a Tesseract API, annotated examples, a historical benchmark and unit tests. An edited OCR engine and untracked comparison scripts and selection images predated this work. They were inspected and retained. The earlier selection images have no part in the new benchmark or Colab bundle.

| Check before installing | Observation |
| --- | --- |
| Operating system and CPU | Windows 11 build 26300, Intel64 Family 6 Model 154, 12 logical processors |
| Memory and storage | 15.73 GiB physical RAM. Around 1 GiB was available at inspection. Initial free disk space was about 28 GiB. These snapshots change with other workloads. |
| GPU | NVIDIA GeForce RTX 4060 Laptop GPU, 8,188 MiB VRAM, WDDM driver 596.49. NVIDIA-SMI advertised CUDA 13.2 driver compatibility. PyTorch was absent in the initial interpreter. |
| Python | Default Python 3.13.1. The Windows launcher also listed Python 3.12, 3.11, 3.10 and 3.9. |
| OCR and tooling | Tesseract 5.4.0.20240606 with English weights, Git 2.47.1.windows.1 and GitHub CLI 2.97.0. FastAPI, Pydantic, Pillow and HTTPX were present. The selected Qwen weights and Transformers were absent. |
| Baseline | All 17 original unit tests passed before the API change. The remote pointer was verified with a read-only git query. |

## Engineering decisions and verification

1. Reuse the existing Python package and preserve `/v1/passports/extract`. A clean-room rewrite would have lost the reference behavior and its measured history. The current service uses the same character geometry through its OCR adapter.
2. Audit all nine candidate repositories before selecting weights. Compare the native 2B and 8B Qwen3-VL checkpoints, and a pinned document LoRA on its matching 2B parent. Several other candidates had incomplete weights, unclear training provenance or a different artifact type from the name. [Model audit](MODEL_RESEARCH.md)
3. Keep the production runtime offline. Uploads and OCR text stay in memory. Only the explicit model-fetch command uses the network. Add a bounded multipart request, an enabled-model allowlist, a single resident adapter and a strict field/evidence schema.
4. Build identity-grouped, versioned synthetic splits; retain the official German specimens as a separate development check. Lock the reliability rules before examining the held-out results. Compare the default and best English Tesseract weights on identical images. [Dataset](../datasets/README.md) · [Comparison](../results/comparison.md)
5. Exercise the local CPU installation in isolation. Run unit and HTTP contract tests, start a Uvicorn server on loopback, fetch health and Swagger, and send the clean fictional worksheet over a real multipart connection. All twelve returned values agreed with the annotation. The checked-in response includes measured duration and weights identity. [Recorded response](../results/demo-response.json)
6. Prepare three Colab notebooks with a checked source bundle containing only required code and synthetic test fixtures. Compile all notebook cells and test the bundle's unpacking checks and in-process development benchmark locally. The notebooks record skipped and failed configurations separately. [Colab workflow](COLAB.md)

The older published metrics describe the seven-field task. Current interview materials use separate measurements for the expanded data contract. Review the observed accent errors and reduced coverage on the official specimens before drawing conclusions about a deployment population.

The final CPU replay used the isolated Python 3.13 environment. Project tests caught a semantic edge case: a string of filler characters can have a valid check digit for an empty mandatory identifier. A regression test now requires the mandatory raw-zone content before returning the whole MRZ. After that change the same test and validation splits were run again with both weight sets. The field outcomes were unchanged. Each final JSON records the source digests of its run.

The same visual/MRZ observations were also replayed on the five validation images with one evidence source enabled at a time. Both single-source policies returned a number on the constructed conflict. The combined policy withheld it. That example supports cross-checking disagreements but is too small to estimate their population frequency. [Validation ablation](../results/validation-ablation.json)

## Local VLM execution

A CUDA tensor calculation verified PyTorch 2.9.1+cu128 on the RTX 4060 Laptop GPU. Windows error 1455 interrupted the original single-file load. The project sharding utility checked the 4,255,140,312-byte base checkpoint against its Hub SHA-256, preserved all 625 tensor payloads and rewrote only their storage layout into 30 files. The local adapter loaded these shards with SDPA and recorded all base-model parameters on cuda:0. Neither the driver settings nor the pagefile configuration were changed. [Sharding utility](../scripts/shard_checkpoint.py) · [Base GPU run](../results/vlm/qwen2b-fp16-test.json)

A clean archive of local commit `19ab296` passed all 45 tests and the two-image development evaluation using the isolated CPU environment. It reproduced 23 correct values on 23 readable fields and one correct null. The earlier untracked selection images and local weight caches are excluded from the commit.

All three VLM runs completed on the ten-image test split with the same manifest. The adapter's restored parameters were checked before the tuned run. The Qwen checkpoint loader then reported 625 FP16 parameter tensors for the unquantized base and 300 packed uint8 tensors plus 325 FP16 tensors for the NF4 base. The CPU reports predate the Windows sharding option in the optional VLM loader. Their file fingerprints for the actual OCR, resolver and API implementations match the measured versions. The three GPU reports fingerprint the sharding-aware loader. [Completed model comparison](../results/comparison.md)

The GitHub connector identified the original repository as private. The delivery branch was prepared locally. Publishing that branch and granting interviewers access are separate repository-owner actions.

## 15 December 2026

The GitHub branch and checkout matched at 4e5c3f2. [Release review and plan](RELEASE_PLAN.md) covers the three latest commits. The original 82 tests passed in the working environment. Added the missing direct NumPy dependency, installed a separate Python 3.13.2 environment and checked the new suite. FastAPI, Pillow and Starlette were updated together after checking [PyPI release metadata](https://docs.pypi.org/api/json/). The subsequent query found zero active advisory entries across the 21 installed distributions. This point-in-time check excludes the OS, Tesseract, experimental environments and unknown issues. Starlette warned of future removal of the httpx compatibility path for TestClient.

Recomputed seven pilot analysis tables and six validation tables. They matched the committed CSVs. On the original Pillow version both readers' crop digests matched the reconstructed inputs for 80 template and 80 photo views. The historical model inference was not repeated. Regenerated standalone notebooks 04 and 05 to keep the shared scoring source synchronized.

Exercised both original API routes on 80 validation photos using TestClient. Neither returned any of the seven scored fields. The updated runtime found no two-view MRZ grid on the same ordered JPEGs. Keep the eight MiB limit until intake policy is agreed. Separate loopback tests on the protected launcher confirmed seven exact fields on the public specimen and abstention on a conflicting synthetic number. The service was stopped after testing. The new suite passed 91 tests. No external rollout or final-split inference was performed.

The subsequent [FastMRZ demo](RENDER.md) keeps the local default unchanged and raises the container limit to ten MiB to include the largest validation JPEG. All 97 tests passed in a clean Windows environment. Checked the packaged source on loopback with a fresh token and validated the Blueprint against the Render schema. See the [full-page report](../results/validation80/fastmrz-release.md). Docker and the Render environment remain untested.
