"""Send a frozen split through the installed API and record a complete run."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import threading
from collections import Counter
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from statistics import median
from time import perf_counter

import psutil
from fastapi.testclient import TestClient

from .metrics import FIELDS, classify, score


ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "datasets" / "manifest.json"
MIB = 1024 ** 2


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_cases(manifest_path, split):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    root = manifest_path.resolve().parent
    identities, hashes, files = {}, {}, set()
    for case in manifest["cases"]:
        group, name, partition = case["group"], case["file"], case["split"]
        path = (root / name).resolve()
        if (not path.is_relative_to(root) or path in files
                or partition not in {"development", "validation", "test"}):
            raise ValueError("Invalid file or partition in manifest")
        digest = sha(path)
        if digest != case["sha256"]:
            raise ValueError(f"Image hash mismatch: {name}")
        if identities.setdefault(group, partition) != partition or hashes.setdefault(digest, partition) != partition:
            raise ValueError("Source identity or image hash occurs in multiple splits")
        files.add(path)
        expected = case["expected"]
        if set(expected) != set(FIELDS) or set(case["unavailable"]) != {k for k, v in expected.items() if v is None}:
            raise ValueError(f"Incomplete annotation: {name}")
    selected = [c for c in manifest["cases"] if c["split"] == split]
    if not selected:
        raise ValueError(f"Empty split: {split}")
    return manifest["version"], selected


class MemorySampler:
    """Process-tree RSS sampling includes the Tesseract subprocess."""

    def __init__(self):
        self.process = psutil.Process()
        self.stop = threading.Event()
        self.peak = 0
        self.thread = threading.Thread(target=self.run, daemon=True)

    def sample(self):
        rss = 0
        for process in [self.process, *self.process.children(recursive=True)]:
            try:
                rss += process.memory_info().rss
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        self.peak = max(self.peak, rss)

    def run(self):
        while not self.stop.wait(0.05):
            self.sample()

    def __enter__(self):
        self.sample()
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join()
        self.sample()


def inventory(model):
    packages = {}
    for name in ("Pillow", "fastapi", "starlette", "pydantic", "httpx", "python-multipart", "psutil",
                 "torch", "transformers", "huggingface-hub", "peft", "accelerate", "bitsandbytes"):
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    gpu = None
    if shutil.which("nvidia-smi"):
        try:
            gpu = subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                                           "--format=csv,noheader"], text=True, timeout=15).strip()
        except (OSError, subprocess.SubprocessError):
            pass
    paths = [*sorted((ROOT / "passport_reader").glob("*.py")), *sorted((ROOT / "benchmarks").glob("*.py"))]
    env = {"platform": platform.platform(), "cpu": platform.processor() or platform.machine(),
           "logical_cpus": psutil.cpu_count(), "ram_mib": round(psutil.virtual_memory().total / MIB),
           "gpu_inventory": gpu, "python": platform.python_version(), "packages": packages,
           "source_sha256": {p.relative_to(ROOT).as_posix(): sha(p) for p in paths},
           "requested_settings": {k: os.environ.get(k) for k in
                                  ("PASSPORT_DEVICE", "PASSPORT_PRECISION", "PASSPORT_MODELS", "PASSPORT_DEFAULT_MODEL")}}
    if model == "tesseract-td3":
        from passport_reader.engine import _binary
        binary = Path(_binary())
        env["tesseract_version"] = subprocess.check_output([str(binary), "--version"], text=True).splitlines()[0]
        # --list-langs prints the effective path, including distribution-specific Linux layouts.
        listing = subprocess.check_output([str(binary), "--list-langs"], text=True)
        directory = listing.partition('"')[2].partition('"')[0]
        weights = Path(directory) / "eng.traineddata"
        env["eng_traineddata_sha256"] = sha(weights) if directory and weights.is_file() else None
        env["device_used"] = "cpu"
    return env


def evaluate(manifest_path, model, split):
    from passport_reader.api import app, registry
    version, cases = load_cases(manifest_path, split)
    dataset_dir = manifest_path.parent
    env = inventory(model)
    responses = []
    reference = None
    failure = None
    dataset = {"version": version, "manifest_sha256": sha(manifest_path), "split": split,
               "images": len(cases), "source_groups": len(set(c["group"] for c in cases))}
    with TestClient(app) as client, MemorySampler() as memory:
        # Start CUDA counters before the first request, which may load weights.
        cuda = None
        if model != "tesseract-td3" and os.getenv("PASSPORT_DEVICE", "auto") != "cpu":
            import torch
            if torch.cuda.is_available():
                cuda = torch.cuda
                cuda.reset_peak_memory_stats()
        for case in cases:
            path = dataset_dir / case["file"]
            data = path.read_bytes()
            mime = "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
            start = perf_counter()
            try:
                response = client.post("/extract", params={"model": model}, files={"file": ("sample" + path.suffix, data, mime)})
                response.raise_for_status()
            except Exception as exc:
                failure = {"file": case["file"], "error_type": type(exc).__name__,
                           "http_status": getattr(getattr(exc, "response", None), "status_code", None)}
                break
            elapsed = round(1000 * (perf_counter() - start), 3)
            body = response.json()
            if reference is not None and body["model"] != reference:
                raise ValueError("Model revision changed within a run")
            reference = body["model"]
            actual = {**body["data"], "document_type": body["document_type"]}
            evidence = body["validation"]["fields"]
            if set(actual) != set(FIELDS) or set(evidence) != set(FIELDS):
                raise ValueError("Response contract differs from scoring fields")
            responses.append({**case, "actual": actual,
                              "sources": {key: evidence[key]["sources"] for key in FIELDS},
                              "states": {key: evidence[key]["state"] for key in FIELDS},
                              "checks": body["validation"]["checks"], "status": body["status"],
                              "api_request_ms": elapsed, "processing_time_ms": body["processing_time_ms"],
                              "outcomes": {key: classify(key, case["expected"][key], actual[key]) for key in FIELDS}})
            print(f"{model}: {len(responses)}/{len(cases)} images", file=sys.stderr, flush=True)
        peak_vram = round(cuda.max_memory_allocated() / MIB, 2) if cuda is not None else None
    env["loaded_runtime"] = registry.runtime()
    report = {"measured_at_utc": datetime.now(timezone.utc).isoformat(), "configuration": model, "model": reference,
              "environment": env, "dataset": dataset, "completed_images": len(responses), "cases": responses}
    if failure is not None:
        return {**report, "run_status": "incomplete", "failure": failure}
    timings = [case["api_request_ms"] for case in responses]
    summary = score(responses)
    return {**report, "run_status": "completed", **summary,
            "selective": {"as_returned": summary["overall"], "both_zones_only": score(responses, True)["overall"]},
            "performance": {"first_request_ms": timings[0], "median_request_ms": median(timings),
                            "median_after_first_ms": median(timings[1:]) if len(timings) > 1 else None,
                            "median_processing_ms": median(case["processing_time_ms"] for case in responses),
                            "peak_sampled_process_tree_rss_mib": round(memory.peak / MIB, 2),
                            "peak_cuda_allocated_mib": peak_vram},
            "states": dict(Counter(state for item in responses for state in item["states"].values()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--model", default="tesseract-td3")
    parser.add_argument("--split", choices=("development", "validation", "test"), default="test")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = evaluate(args.manifest, args.model, args.split)
    except Exception as exc:
        report = {"measured_at_utc": datetime.now(timezone.utc).isoformat(), "configuration": args.model,
                  "run_status": "failed", "failure": {"error_type": type(exc).__name__}}
        print(f"Benchmark failed: {exc}", file=sys.stderr)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    if report["run_status"] != "completed":
        print(json.dumps(report["failure"]), file=sys.stderr)
        raise SystemExit(1)
    print(json.dumps({"model": report["model"], "dataset": report["dataset"], "overall": report["overall"]}, indent=2))


if __name__ == "__main__":
    main()
