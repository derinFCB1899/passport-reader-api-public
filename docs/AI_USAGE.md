# AI-assisted development disclosure

## MIDV-2020 pilot

The user proposed the model comparison in Colab and chose to start with MRZ reading. Codex researched dataset access, inspected the four passport annotation files and flagged two incomplete references. It chose the 20 paired pilot documents and the shared evaluation rules, implemented the [notebook](../notebooks/04_midv2020_colab.ipynb), and ran the readers locally. Codex detected an EXIF orientation problem by inspecting sample crops and discarded the affected trial. Only corrected, paired runs contribute to the pilot report. Models received image crops without reference text. The dataset authors supplied the reference transcriptions and document coordinates.

Codex reviewed the [Hugging Face model cards](HF_MRZ_MODELS.md), wrote the ONNX adapters and added the new readers to the standalone Colab notebook. It ran the comparisons locally and evaluated an exploratory three-resize agreement rule after observing two FastMRZ field errors. The rule retained both errors. Only pilot data informed this exploration. The validation and test splits remain separate.

## Full-page comparison

The user chose Nuqta, Xiaomi and GLM-OCR for a Colab comparison. Codex wrote [notebook 05](../notebooks/05_pasaport_tam_sayfa.ipynb), the common prompt, the evaluation code and the tests. The browser connection failed before opening Colab. Codex ran the local comparison with GGUF weights using llama.cpp on an RTX 4060 Laptop GPU. It added a separate post-hoc inspection of visible-zone labels after seeing dates returned in printed form. The strict primary score retains the original rules. Local GGUF scores do not predict Colab scores with the original weights.

## Earlier API work

OpenAI Codex, including parallel coding and research agents, implemented and evaluated this revision in the shared repository. The user supplied the case-study brief, initial model list, hardware context and the earlier repository. The earlier README credited Codex with the initial seven-field reader, tests and specimen selection.

| Area | Contribution by Codex | Evidence available to a reviewer |
| --- | --- | --- |
| Model and dataset research | Checked public Hub inventories, weight files, adapter configurations, licenses, author cards and dataset documentation. Wrote the shortlist and identified missing evidence. | The research report links pinned upstream artifacts. Claims about training data or published accuracy are attributed to the publisher. [Model research](MODEL_RESEARCH.md) · [Dataset provenance](../datasets/README.md) |
| Architecture and implementation | Extended the existing Python package, wrote the multipart API, model lifecycle, shared observations and evidence policy, TD3 validation, optional Qwen integration, and Colab setup. | Source code, pinned requirements, schema and OpenAPI. [Architecture](ARCHITECTURE.md) |
| Debugging and tests | Exercised the old suite, tested request parsing, model reuse, malformed model responses, date ambiguity, check digits, conflict behavior, negative controls and benchmark denominators. Compared output with fixture ground truth. | Runnable unittest suite and recorded example from a real loopback HTTP request. [Tests](../tests) · [Demo response](../results/demo-response.json) |
| Ground truth and benchmark design | Invented records, rendered synthetic pages with known masks, assigned correlated variants to identity groups, defined scoring, and implemented the measurement/reporting code. Transcribed the two existing official German examples for a separate check. | Hashes, labels, generator, per-field decisions, run metadata and source digests. [Synthetic manifest](../datasets/manifest.json) · [Official-specimen report](../results/tesseract-specimens.json) |
| Executed experiments | Ran the local API, default/best English OCR comparisons, evidence ablation, and GPU comparisons of Qwen 2B FP16, its document adapter, and Qwen 2B NF4. Measurements count abstentions and incorrect accepted values separately. | [Machine-readable results](../results) · [Benchmark comparison](../results/comparison.md) |
| Documentation and demo | Prepared the documentation and Turkish demo based on the implementation and recorded outputs. | [Demo](../demo/) · [Development log](DEVELOPMENT_LOG.md) |

During the delivery check, Codex reproduced a conflicting passport number on the seven-field endpoint, added the visual veto, and reran the nine HTTP examples and the conflict control. Codex also rescored the recorded multi-model API responses on the seven requested fields and repeated the default CPU test. The comparison uses the saved GPU runs. [Seven-field results](../results/seven-fields.md)

The synthetic labels come from source records fixed before inference. The same AI-assisted engineering process designed the fixtures and the service. The official labels have no independent human annotation review. Measured values were computed by executing code against those labels. Model-card assertions and architectural expectations have a different evidentiary basis. Human reproduction, manual code authorship and independent human review have not been claimed.

The Windows GPU experiments used the same pinned 2B weights as the Colab configuration, repackaged into smaller safetensors shards because Windows could not map the single file. Codex generated the sharding utility, verified the original digest and each copied tensor payload, installed the local GPU stack and ran inference on synthetic documents. The loaded device and dtype appear in each completed report. [GPU evidence](../results/vlm) · [Reproduction steps](../README.md#windows-checkpoint-loading)

## 15 December 2026 release review

Codex and two AI review agents compared the latest three commits with the case brief and repository rules. Codex implemented the HTTP checks, aggregate full-photo benchmark, dependency and reporting changes, tests and release plan. It re-scored existing transcripts, compared reconstructed crop digests and ran the two Tesseract routes on validation photos locally. It separately tested the revised service on loopback. It did not rerun the recognition models on the crops, evaluate the final split, send documents to a cloud service, or obtain human sign-off. Dependency checks used public package names and versions.

## FastMRZ demo package

The project owner supplied a working tree with the FastMRZ integration, selected a free demo and authorized a branch push. Codex extended the benchmark for authenticated loopback HTTP, added regression checks and container startup support, wrote the Docker and Render files, validated the Blueprint schema and prepared the [measurement report](../results/validation80/fastmrz-release.md). These engineering and reporting steps used substantial AI assistance. The measurements compare API responses directly with dataset labels. No language model judged or filled passport fields. The packaged application uses FastMRZ and Tesseract locally in the worker. This packaging step preceded the [Render deployment](RENDER.md).

## Automatic retries

Codex analyzed empty reads on the 80 validation images, prototyped and integrated alternate crops, scales and page boundaries, added regression tests, ran both API routes and wrote the [before-and-after report](../results/validation80/fastmrz-retry.md). Reference corners were only used in a separate diagnostic. The HTTP run used original images. The validation set informed the implementation, so the results require independent confirmation.

## Held-out evaluation

Codex wrote the split checks, checkpointing, grouped scoring and bootstrap report for the [298 test documents](../results/holdout298/README.md). Codex ran the unchanged reader on original photos through both HTTP routes. After scoring, Codex used annotated crops and pixel comparisons to investigate four mismatches. No reference values or reported scores were revised. The two suspected mismatched references have no independent human confirmation.

## Perspective and glare

Codex prototyped image processing on difficult samples, implemented MRZ geometry fitting, local contrast correction, tests and paired scoring, and wrote the [comparison](../results/geometry/README.md). Both the 80 validation images and errors from the earlier 298-image test informed development. The replay used original JPEGs. No OCR text was filled by a language model. The independent MIDV-500 check followed this development run.

## Local reflection experiment

The project owner proposed testing glare detection, enhancement and readability on the 17 remaining empty cases. Codex inspected sample crops, designed the cell masks and field acceptance rules, implemented the fallback and recapture guidance, wrote regression tests, ran the local API comparison and prepared the [results](../results/glare/README.md). These decisions were informed by the same cases used for scoring. FastMRZ transcribed the pixels and the API applied deterministic checks. No generative model reconstructed illegible content.

## External test with new specimens

The project owner requested an independent check against 90% accuracy. Codex researched public datasets, selected MIDV-500, checked reference overlap, fixed the [protocol](../results/external500/protocol.md) before scoring, implemented the measurement and tests, ran the local API and wrote the [report](../results/external500/README.md). The reader stayed unchanged. Reference strings came from publisher annotations. The camera-pair breakdown was exploratory and took place after scoring.

## Phone upload fix

The user reported HTTP 415 on iOS. Codex reproduced the rejection locally with JPEG bytes and missing, generic or stale HEIF media types, implemented byte-based uploads and a restricted fallback on the demo endpoint, and added regression tests. The embedded browser returned seven fields on a large local JPEG specimen. This test does not establish which header the original device sent or verify native HEIC decoding on physical iOS hardware.

At the user's request, Codex removed the short-year warning and color highlight from the demo. The reader and the dates it returns did not change. Codex checked the UI with simulated full, partial and empty results and ran the demo tests.

The [local JPEG replay](../results/validation80/demo-phone.md) used 80 existing validation images. Codex implemented the demo route comparison and tested date normalization. The [recorded counts](../results/validation80/demo-phone.json) cover the server-side demo path. They do not measure browser HEIC support.

## Model selection and testing decisions

The project owner chose FastMRZ for API integration following the [paired comparison](../results/validation80/summary.csv), requested an end-to-end retest on 80 full photos and later asked for an independent evaluation on other passports. Codex wrote most of the application code, ran the tests, investigated failures and contributed to analysis and reporting. For the independent evaluation, Codex selected MIDV-500 and implemented the evaluation protocol. The project owner also chose Nuqta, Xiaomi and GLM-OCR for an earlier comparison.

Codex ran 137 automated tests and exercised the local API and demo with the three bundled examples. It checked the raw and multipart endpoints and the saved JSON responses.

## Hosted demo check

In a separate browser check, Codex used the [Render demo](https://passport-reader-demo.onrender.com/) with the three built-in specimens. The clean example returned seven fields in 19.2 seconds. The conflict example returned six fields in 7.9 seconds and withheld the passport number. The masked example returned seven nulls in 8.9 seconds. Uploading the same fictional conflict example through the file picker and selecting “Oku” reproduced the six-field response in 8.3 seconds. All four JSON responses matched the local examples. The times are individual readings from the interface after the service woke up. This check covered three distinct specimens in a desktop browser and did not test iOS or HEIC uploads.
