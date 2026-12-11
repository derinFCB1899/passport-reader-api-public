# Architecture

## Request to field decision

1. The HTTP layer bounds the multipart envelope and actual file, checks its declared and decoded formats, rejects oversized or multiframe images, applies EXIF orientation and converts pixels to RGB in memory.
2. The registry selects one enabled adapter, lazily initializes it and serializes inference. A worker keeps one active configuration. Switching releases its previous model references. Using one worker avoids multiplying GPU allocations.
3. The CPU adapter reads the printed visual inspection zone (VIZ) and the MRZ in two image views. It locates the TD3 character grid, then reads field-aligned crops with the installed English Tesseract LSTM. The alternative Hugging Face path uses a fixed prompt and greedy decoding on a bounded-resolution page, checks the lower-zone transcription on a second crop, and obtains a separate upper-zone view for visual field proposals. Every model reads pixels locally.
4. Each adapter supplies typed observations to one resolver. It parses TD3, checks individual digits and the composite digit, compares visual and machine-readable spellings, and assigns a value or a reason for abstention. It can accept an intact checked field when another is missing. An observed conflict can suppress the raw zone as well as the disputed field. [Detailed rules](RELIABILITY.md)
5. FastAPI validates the returned structure. A field identifies the evidence source and decision. Dates require a full year supported by visual text and a possible calendar day. Two-digit years in the legacy response preserve the original contract. The new response is deliberately larger so a caller can distinguish a conflict from an unobserved field.

## Boundaries in the code

| Component | Responsibility |
| --- | --- |
| `passport_reader/api.py` | Upload limits, in-memory parsing and decoding, HTTP status codes and both API contracts |
| `config.py`, `registry.py` | Environment parsing, fixed model allowlist, worker lifecycle and model selection |
| `engine.py`, `ocr.py` | Reused character-grid and crop logic, legacy field extractor, labeled visual text and current OCR observations |
| `vlm.py`, `scripts/fetch_model.py` | Offline inference from commit-pinned weights, separate opt-in download command, strict bounded JSON parsing |
| `td3.py`, `reliability.py`, `schema.py` | Positional parsing, evidence and decisions, strict output contract |
| `benchmarks/`, `datasets/` | Same multipart contract in evaluation, split validation and hashing, denominators, artifact generation |

Tesseract runs a short-lived child process per OCR batch. The binary path and model identity are cached, while Tesseract initializes the recognizer in each process. The VLM adapter holds its processor and neural network in the worker. Full-page Tesseract text stays inside the adapter and filenames never select a model or an output path.

## Scope and known failure modes

TD3 pages share the two-line MRZ structure across issuers. Current VIZ label recognition uses English labels and the native OCR language pack. Rotated grids, unusual layouts, missing rows, multilingual headings, truncation, extended document numbers and ambiguous numeric dates can lower coverage. Two views often share their errors. A valid check digit also leaves some transpositions and many unchecked fields undetected. Visually similar letters, accent loss and generative reconstruction are possible. This system provides transcription evidence. Authenticity or identity assurance would require different evidence.

The VLM gate intentionally suppresses standalone visual-only outputs. It can discard a correct name because a different MRZ character changes between views. The benchmark therefore evaluates the deployed readers, including their abstention policies. To study training effects, hold the base, prompt, rendering, precision, hardware and split fixed. The size comparison also changes architecture capacity, so report it as a configuration comparison.

The original git history preserves the seven-field service, test expectations and previously published numbers. A raw-body client can continue calling the same route. New clients should use multipart extraction.

For the tuned model, initialization reads back the active LoRA state and compares its parameter names, shapes and values against the pinned adapter file. A missing or partly applied adapter causes initialization to fail. The base comparison and the tuned comparison share the upstream image processor and tokenizer, which avoids confounding the change in learned parameters with a different input format.
