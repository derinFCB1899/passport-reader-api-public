"""Compare passport readers on development images and validate a locked choice."""

import hashlib
import json
import os
import platform
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from statistics import median
from time import perf_counter

from PIL import Image, ImageOps

from evaluation.measure import FIELDS, HERE, classify, summarize


DEVELOPMENT_LABELS = HERE / "labels.json"
REGRESSION_LABELS = HERE / "holdout" / "labels.json"
WARMUP = HERE / "samples" / "kaya.png"
Predictor = Callable[[Image.Image], dict[str, str | None]]


@dataclass(frozen=True)
class ModelSpec:
    """Use a fresh predictor factory and JSON metadata identifying its weights and settings."""

    model_id: str
    load: Callable[[], Predictor]
    metadata: dict


def _image(path):
    with Image.open(path) as source:
        return ImageOps.exif_transpose(source).convert("RGB")


def _dataset(labels_path):
    path = Path(labels_path)
    label_bytes = path.read_bytes()
    manifest = json.loads(label_bytes)
    cases = []
    names = set()
    for item in manifest["cases"]:
        name = item["file"]
        if name in names:
            raise ValueError(f"Duplicate image name: {name}")
        names.add(name)
        expected = dict(manifest["profiles"][item["profile"]])
        if set(expected) != set(FIELDS) or not set(item["hidden"]) <= set(FIELDS):
            raise ValueError(f"Invalid reference fields for {name}")
        for field in item["hidden"]:
            expected[field] = None
        if not all(value is None or isinstance(value, str) and value for value in expected.values()):
            raise ValueError(f"Invalid reference value for {name}")
        sample_path = path.parent / "samples" / name
        with _image(sample_path) as image:
            digest = hashlib.sha256(str(image.size).encode("ascii"))
            digest.update(image.tobytes())
        cases.append({
            "file": name, "group": item["group"], "expected": expected,
            "sha256": hashlib.sha256(sample_path.read_bytes()).hexdigest(),
            "pixel_sha256": digest.hexdigest(),
        })
    if not cases:
        raise ValueError("Dataset has no cases")
    return {"labels_sha256": hashlib.sha256(label_bytes).hexdigest(), "sample_count": len(cases), "cases": cases}


def _environment():
    packages = {}
    for name in ("Pillow", "onnxruntime", "rapidocr-onnxruntime", "numpy"):
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            pass
    sources = (HERE.parent / "passport_reader" / "engine.py", HERE / "ocr_models.py")
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "python": platform.python_version(),
        "packages": packages,
        "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources if p.is_file()},
    }


def _milliseconds(start):
    return round(1000 * (perf_counter() - start), 3)


def _check_prediction(prediction):
    if not isinstance(prediction, dict) or set(prediction) != set(FIELDS):
        raise ValueError("Prediction must contain all seven passport fields")
    if not all(value is None or isinstance(value, str) for value in prediction.values()):
        raise ValueError("Prediction values must be strings or null")


def _run_model(spec, dataset, labels_path):
    result = {
        "model_id": spec.model_id, "metadata": json.loads(json.dumps(spec.metadata)),
        "status": "running", "initialization_ms": None, "warmup_ms": None,
        "median_latency_ms": None, "overall": None, "by_field": {}, "by_group": {}, "cases": [],
    }
    totals = Counter()
    fields = defaultdict(Counter)
    groups = defaultdict(Counter)
    latencies = []
    stage = "initialization"
    try:
        start = perf_counter()
        predict = spec.load()
        result["initialization_ms"] = _milliseconds(start)
        stage = "warmup"
        with _image(WARMUP) as image:
            start = perf_counter()
            warmup = predict(image)
            result["warmup_ms"] = _milliseconds(start)
            _check_prediction(warmup)
        for sample in dataset["cases"]:
            name = sample["file"]
            stage = f"prediction: {name}"
            with _image(Path(labels_path).parent / "samples" / name) as image:
                start = perf_counter()
                actual = predict(image)
                elapsed = _milliseconds(start)
            _check_prediction(actual)
            latencies.append(elapsed)
            observed = {}
            counts = Counter()
            for key in FIELDS:
                expected = sample["expected"][key]
                outcome = classify(expected, actual[key])
                observed[key] = {"expected": expected, "predicted": actual[key], "outcome": outcome}
                counts[outcome] += 1
                fields[key][outcome] += 1
            result["cases"].append({"file": name, "latency_ms": elapsed, "scores": summarize(counts), "fields": observed})
            totals.update(counts)
            groups[sample["group"]].update(counts)
    except Exception as error:
        result.update(status="failed", error={"stage": stage, "type": type(error).__name__, "message": str(error)})
        return result
    result.update(
        status="ok", median_latency_ms=median(latencies), overall=summarize(totals),
        by_field={k: summarize(v) for k, v in fields.items()},
        by_group={k: summarize(v) for k, v in groups.items()},
    )
    return result


def evaluate_model(spec: ModelSpec, labels_path=DEVELOPMENT_LABELS):
    """Score one model, including explicit execution failures, on any compatible manifest."""
    dataset = _dataset(labels_path)
    return {**_run_model(spec, dataset, labels_path), "dataset": dataset, "environment": _environment()}


def _select(models, baseline_id):
    eligible = []
    reasons = {}
    for model_id, result in models.items():
        problems = []
        if result["status"] != "ok":
            problems.append("run_failed")
        else:
            scores = result["overall"]
            if scores["wrong"]:
                problems.append("wrong_visible_value")
            if scores["filled_unreadable"]:
                problems.append("filled_unreadable")
            if scores["correct"] == 0:
                problems.append("no_correct_value")
        reasons[model_id] = problems
        if not problems:
            eligible.append(model_id)
    # Maximize correct visible fields. In a tie retain the incumbent, then order by model ID.
    eligible.sort(key=lambda k: (-models[k]["overall"]["correct"], k != baseline_id, k))
    return {"model_id": eligible[0] if eligible else None, "eligible": eligible, "reasons": reasons,
            "baseline_id": baseline_id, "tie_break": "baseline_then_lexicographic_model_id"}


def _head_to_head(dataset, models):
    scores = {k: {case["file"]: case["scores"] for case in run["cases"]} for k, run in models.items()}
    return [{"file": case["file"], "models": {k: rows.get(case["file"]) for k, rows in scores.items()}}
            for case in dataset["cases"]]


def _index_specs(specs):
    index = {}
    for spec in specs:
        if not spec.model_id or spec.model_id in index:
            raise ValueError(f"Empty or duplicate model ID: {spec.model_id!r}")
        index[spec.model_id] = spec
    if not index:
        raise ValueError("At least one model is required")
    return index


def _exclude_seen(dataset, previous):
    known = {case["pixel_sha256"] for data in previous for case in data["cases"]}
    overlap = [case["file"] for case in dataset["cases"] if case["pixel_sha256"] in known]
    if overlap:
        raise ValueError(f"Previously used image(s): {', '.join(overlap)}")


def compare_models(specs: Iterable[ModelSpec], labels_path=DEVELOPMENT_LABELS, baseline_id="tesseract-fast"):
    """Compare on development data only. Results and selection are JSON-serializable."""
    specs = _index_specs(specs)
    dataset = _dataset(labels_path)
    _exclude_seen(dataset, [_dataset(REGRESSION_LABELS)])
    models = {k: _run_model(spec, dataset, labels_path) for k, spec in specs.items()}
    return {
        "schema_version": 1, "measured_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": _environment(), "dataset": dataset,
        "timing": {"unit": "ms", "warmup_image": WARMUP.name, "warmup_calls": 1,
                   "timed_calls_per_image": 1, "aggregate": "median_over_images",
                   "includes": "in-memory RGB image to seven-field dict; excludes file decode and scoring"},
        "models": models, "head_to_head": _head_to_head(dataset, models), "selection": _select(models, baseline_id),
    }


def validate_locked_model(development_report, specs: Iterable[ModelSpec], labels_path):
    """Evaluate only the locked winner. Supply independently sourced, previously unused documents.

    Pixel equality catches duplicate images, including renamed or losslessly repackaged copies.
    The dataset owner must identify new captures or transformations of a previously seen document.
    """
    model_id = development_report["selection"]["model_id"]
    if model_id is None:
        raise ValueError("Development produced no eligible model")
    spec = _index_specs(specs)[model_id]
    if spec.metadata != development_report["models"][model_id]["metadata"]:
        raise ValueError("Model metadata changed after selection")
    if _environment()["source_sha256"] != development_report["environment"]["source_sha256"]:
        raise ValueError("Extraction code changed after selection")
    dataset = _dataset(labels_path)
    _exclude_seen(dataset, [development_report["dataset"], _dataset(DEVELOPMENT_LABELS), _dataset(REGRESSION_LABELS)])
    return {**_run_model(spec, dataset, labels_path), "dataset": dataset, "environment": _environment()}
