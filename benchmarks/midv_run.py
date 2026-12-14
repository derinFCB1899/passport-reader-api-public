"""Recognition-only comparison. Each reader gets only the two common RGB crops."""

import csv
import gc
import hashlib
import io
import json
import os
import platform
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path
from time import perf_counter

if __package__:
    from .midv_data import prepare_midv
    from .midv_ocr import make_easyocr, make_ppocr
    from .midv_qwen import make_qwen
    from .midv_scoring import MRZ_FIELDS, score_mrz, summarize_mrz


def tess_command():
    exe = os.getenv("TESSERACT_CMD") or shutil.which("tesseract")
    return exe or str(Path(os.getenv("ProgramFiles", "C:/Program Files")) / "Tesseract-OCR/tesseract.exe")


def make_tesseract():
    exe = tess_command()

    def read(image):
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        proc = subprocess.run([exe, "stdin", "stdout", "-l", "eng", "--oem", "1", "--psm", "7"],
                              input=buf.getvalue(), capture_output=True, check=True, timeout=30)
        return proc.stdout.decode("utf-8").strip()

    return lambda lines: tuple(read(line) for line in lines)


MIDV_READERS = {"Tesseract": make_tesseract, "EasyOCR": make_easyocr,
                "PP-OCRv4": make_ppocr, "Qwen3-VL-2B": make_qwen}


def read_cases(reader, cases, on_progress=None):
    if not cases:
        raise ValueError("No input images")
    reader(cases[0]["lines"])  # A single warm-up, not part of timed inference.
    rows = []
    for i, case in enumerate(cases, 1):
        lines = case["lines"]
        start = perf_counter()
        observed = reader(lines)
        seconds = perf_counter() - start
        if (not isinstance(observed, (tuple, list)) or len(observed) != 2
                or not all(isinstance(line, str) for line in observed)):
            raise ValueError("The reader must return two strings, even when it abstains")
        metrics = score_mrz(case["reference"], observed)
        rows.append({**metrics, "seconds": seconds, "key": case["key"], "view": case["view"],
                     "condition": case["condition"], "raw": observed,
                     "reference_sha256": hashlib.sha256("".join(case["reference"]).encode()).hexdigest(),
                     "pixels_sha256": [hashlib.sha256(line.tobytes()).hexdigest() for line in lines]})
        if on_progress and (i % 5 == 0 or i == len(cases)):
            on_progress(i, len(cases))
    return rows


def midv_results(name, rows):
    result = []
    for view in ("template", "photo"):
        selected = [r for r in rows if r["view"] == view]
        if selected:
            result.append({"model": name, "view": view, **summarize_mrz(selected)})
    return result


def run_midv(cases, names, folder, split):
    """Fail loudly on model/load problems. Never turn them into empty OCR predictions."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    versions = {"python": platform.python_version(), "system": platform.system()}
    for package in ("Pillow", "numpy", "easyocr", "rapidocr-onnxruntime", "onnxruntime",
                    "torch", "torchvision", "transformers"):
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            pass
    runs = {}
    for name in names:
        print(f"{name} · yükleniyor", flush=True)
        reader = MIDV_READERS[name]()
        rows = read_cases(reader, cases, lambda n, total: print(f"{name} · {n}/{total}", flush=True))
        del reader
        gc.collect()
        if name == "Tesseract":
            versions["tesseract"] = subprocess.check_output([tess_command(), "--version"],
                                                            text=True).splitlines()[0]
        if name == "Qwen3-VL-2B":
            torch = sys.modules["torch"]
            versions["gpu"] = torch.cuda.get_device_name(0)
            torch.cuda.empty_cache()
        summary = midv_results(name, rows)
        record = {"split": split, "model": name, "environment": dict(versions),
                  "summary": summary, "rows": rows}
        path = folder / f"{split}-{name}.json"
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        print(summary, flush=True)
        runs[name] = record
    return runs


def export_midv(runs, target):
    """Check exact image alignment before producing the comparison table."""
    if not runs:
        raise ValueError("No successful runs to compare")
    base, table = None, []
    for name, record in runs.items():
        if record["model"] != name:
            raise ValueError("Model name mismatch")
        rows = record["rows"]
        if not rows or any(r["view"] not in ("template", "photo") for r in rows):
            raise ValueError("Missing samples or unknown view")
        if len({(r["key"], r["view"]) for r in rows}) != len(rows):
            raise ValueError("Duplicate input image")
        inputs = (record["split"], [(r["key"], r["view"], r["pixels_sha256"],
                                     r.get("reference_sha256"), r["expected"]) for r in rows])
        if base is not None and base != inputs:
            raise ValueError("Mixed splits, unequal inputs or inconsistent references")
        base = inputs
        table.extend(midv_results(name, rows))
    with Path(target).open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=table[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    return table


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", choices=MIDV_READERS, default=["Tesseract"])
    parser.add_argument("--split", choices=("pilot", "validation", "test"), default="pilot")
    parser.add_argument("--photos", action="store_true")
    parser.add_argument("--data", type=Path, default=Path("private/midv2020"))
    args = parser.parse_args()
    images = prepare_midv(args.data, args.split, args.photos)
    out = args.data / ("paired" if args.photos else "clean")
    run_midv(images, args.models, out, args.split)
