# Run the experiments in Google Colab

## 05 · Full-page passport extraction

Open [05 · Full pages](../notebooks/05_pasaport_tam_sayfa.ipynb) in a fresh GPU runtime. Use **Runtime → Run all**. The notebook fetches the public mock documents and three pinned model revisions directly. The reference annotations and full photos stay separate throughout inference. No repository upload, Drive access or custom model code is needed.

The paired pilot comprises 20 mock passports, with a template and an original EXIF-oriented camera photograph for each. Both are resized proportionally to a maximum edge of 1,440 px. The unmodified camera framing includes background and perspective. The labels never supply page corners or line positions to the readers. All three processors receive the same pixels before their internal resizing. Each model uses its own chat template with the same English instruction and JSON schema. No repair or fallback is applied.

Each completed image is checkpointed to the runtime disk under `midv2020/fullpage/`. If the runtime remains active, rerun section 3 to resume. Download the ZIP from section 6 before disconnecting. It contains aggregate scores, per-field counts and run settings, without pages or names. The checkpoint files include transcriptions and are excluded from the ZIP.

The Colab run uses the original weights with BF16 on supported GPUs or FP16 otherwise. Any local GGUF runs use distinct checkpoints and should be reported separately. Rebuild the standalone notebook with `python -m scripts.build_fullpage_notebook`.

## MIDV-2020 passport pilot

Open [04 · MIDV-2020](../notebooks/04_midv2020_colab.ipynb) in a fresh Colab runtime. This standalone notebook downloads the [public mock document data](https://zenodo.org/records/18786808) directly and needs no project ZIP. Sections 1–3 show one sample and its reference values. In section 4 set `KISA_TUR = True` to compare PP-OCRv4, PP-OCRv6 Medium and FastMRZ on CPU. The full run also includes EasyOCR, Tesseract, OcrDoc Run 6 and, on CUDA, Qwen3-VL-2B. See [model research and local results](HF_MRZ_MODELS.md).

The default pilot uses 20 paired clean pages and phone captures. The download is about 863 MB for the templates and 79 MB for the selected camera images, plus dependencies and weights. If the runtime cannot retrieve HTTP byte ranges, set `TELEFON = False` for the clean trial or place the full Zenodo `photo.tar` in `midv2020/`. Keep the two input types separate when comparing results.

All models receive the same two prelocalized MRZ rows. This measures character recognition and field recovery with a shared parser. End-to-end page localization, independent visual-zone reading and abstentions on deliberately hidden fields need separate evaluation. See [dataset selection](PASSPORT_DATASETS.md). Regenerate the notebook with `python -m scripts.build_midv_notebook` after changing the MIDV modules.

## Earlier API experiments

The notebooks use the current working copy of this project, including unpushed edits. Each one is self-contained. A CPU runtime can run the Tesseract experiments. A CUDA GPU is required for the VLM comparisons as configured here. [Google Colab](https://colab.research.google.com/)

| Notebook | What it measures |
| --- | --- |
| [01 · Model exploration](../notebooks/01_model_exploration.ipynb) | Two development images of the same fictional record. Inspect actual OCR and, on GPU, Qwen 2B outputs, evidence and abstentions on the clean and masked versions. |
| [02 · Model comparison](../notebooks/02_model_comparison.ipynb) | Tesseract on CPU and three VLM configurations on the same ten test images. Compare Qwen 2B with 8B at one precision, and compare the document adapter with its exact 2B parent. |
| [03 · Quantization](../notebooks/03_quantization.ipynb) | A paired FP16/NF4 experiment on the same GPU and checkpoint. Inspect quality, coverage, unsupported fills, latency, and measured host and CUDA memory. |

## Prepare the source

From the project root, run the following command with Python 3.10 or later. It requires only the standard library.

```console
python -m scripts.colab_bundle
```

The command prints the path to `private/colab-source.zip` and its SHA-256. The bundle includes a fixed list of Python modules, pinned requirement files and the 17 hash-verified fictional worksheet and control images with their labels. It reads the working tree directly. Git history, local environments, caches, credentials, private images and results directories fall outside its file list. Review any local edits to included source before uploading it. To create a new bundle after an edit, use a new name, for example `python -m scripts.colab_bundle --output private/colab-source-v2.zip`. [Bundle source and allowlist](../scripts/colab_bundle.py) · [Fixture provenance](../datasets/README.md)

## Run a notebook

1. In Colab, use **File → Upload notebook** and select one of the three local notebooks. Choose a GPU under **Runtime → Change runtime type** for VLM experiments.
2. Run the upload cell and select the source ZIP. Match its printed SHA-256 to the local value. The notebook checks the member list, frozen manifest and each image hash before running project code. Uploading the bundle shares those source files and synthetic labels with the Colab runtime. The notebooks need no GitHub or Hugging Face credentials.
3. Run the setup and experiment cells in order. Setup prints available RAM, disk space, GPU and VRAM. It installs the pinned environment in a fresh virtual environment. The GPU setup verifies torch 2.9.1, torchvision 0.24.1 and CUDA 12.8. The OCR setup installs the English Tesseract package if needed. The benchmark records the installed Tesseract version and English weights hash. [VLM requirements](../requirements-vlm.txt) · [Pinned checkpoint IDs](../passport_reader/config.py)
4. Download the ZIP produced by the final cell before the session expires. Each completed configuration contributes a JSON report. The ZIP also contains the run inventory and resolved package versions, plus a Markdown comparison and field-recall figure when at least one run completed. The notebooks ship with empty outputs. [Benchmark protocol](BENCHMARK_METHODOLOGY.md)

## Hardware and comparison settings

Plan for approximately 4.3 GB of weight storage for 2B, another 17.6 GB for 8B and 13 MB for the adapter. Leave additional space for PyTorch, CUDA libraries, pip's cache and the OS. At FP16, the weights alone occupy about 3.96 GiB (2B) and 16.33 GiB (8B) on the selected device. NF4 still downloads the original base weights. The model cache in `/content/sbm-hf-cache` is shared across reruns in the same live runtime. The inference processes resolve the cached, pinned files offline. [Artifact sizes and sources](MODEL_RESEARCH.md)

Notebook 02 chooses a shared VLM precision from free VRAM and prints it before the experiment. Set its `shared_precision` variable explicitly when reproducing a run. Notebook 03 fixes FP16 as the reference and NF4 as the comparison. Both settings use fresh processes, the same ordered images and the same API. A failed or skipped attempt remains in `run-inventory.json`. Its traceback or subprocess error appears in the cell output. Only complete runs enter the comparison. A CUDA allocation failure can require a larger runtime for the original experiment. Changing precision defines a different configuration. [Model loader](../passport_reader/vlm.py) · [Evaluator](../benchmarks/evaluate.py)
