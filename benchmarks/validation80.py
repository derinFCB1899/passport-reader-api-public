"""Paired validation on the pre-existing MIDV split. Raw transcripts stay in private/."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
from importlib.metadata import version
import json
import platform
from pathlib import Path
import tarfile
from time import perf_counter

from PIL import Image, ImageOps
from .hf_mrz import MODELS, make_fastmrz, make_reader
from .midv_data import (midv_annotations, midv_archive, midv_image, midv_lines, midv_photo_subset,
                        midv_reference, midv_split, photo_condition, rectify_midv)
from .midv_scoring import score_mrz

ROOT = Path("private/midv2020")
OUT = ROOT / "validation80"
FAST, MEDIUM = "FastMRZ-3.1.1", "PP-OCRv6-medium"


def cases(view):
    with tarfile.open(midv_archive(ROOT, "templates"), "r:") as tar:
        meta = midv_annotations(tar)
        split = midv_split(meta)
        keys = split["validation"]
        if len(keys) != 80 or set(keys).intersection(split["pilot"] + split["test"]):
            raise ValueError("Validation split changed")
        if len(set(midv_reference(meta[k]) for k in keys + split["pilot"])) != 100:
            raise ValueError("Repeated identity")
        if view == "photo":
            photos, files = midv_photo_subset(ROOT, tar, keys)
        for key in keys:
            record = meta[key]
            ref = midv_reference(record)
            if None in score_mrz(ref, ref)["expected"].values():
                raise ValueError("Incomplete reference " + key)
            im = midv_image(tar, key)
            condition = "clean"
            if view == "photo":
                with Image.open(io.BytesIO(files[key])) as jpg:
                    source = ImageOps.exif_transpose(jpg).convert("RGB")
                im = rectify_midv(source, photos[key], im.size)
                condition = photo_condition(key.split("/")[1])
            yield key, ref, condition, midv_lines(im, record)


def run(view, workers=None):
    if workers is None:
        workers = 4 if view == "photo" else 5
    OUT.mkdir(parents=True, exist_ok=True)
    inputs = list(cases(view))
    print(view, len(inputs), "complete references", flush=True)
    for model, factory in [(FAST, make_fastmrz), (MEDIUM, lambda: make_reader(MEDIUM))]:
        reader = factory()
        reader(inputs[0][-1])

        def infer(item):
            key, ref, condition, lines = item
            t = perf_counter()
            raw = reader(lines)
            seconds = perf_counter() - t
            return dict(key=key, view=view, condition=condition, raw=raw, seconds=seconds,
                        pixels_sha256=[hashlib.sha256(im.tobytes()).hexdigest() for im in lines],
                        reference_sha256=hashlib.sha256("".join(ref).encode()).hexdigest(),
                        **score_mrz(ref, raw))

        # OpenCV Net.setInput uses shared state. Only the ONNX Runtime session can be shared.
        threads = 1 if model == FAST else workers
        with ThreadPoolExecutor(threads) as pool:
            rows = []
            for i, row in enumerate(pool.map(infer, inputs), 1):
                rows.append(row)
                if not i % 10:
                    print(view, model, i, flush=True)
        path = OUT / f"{view}-{model}.json"
        tmp = path.with_suffix(".part")
        packages = {pkg: version(pkg) for pkg in ("Pillow", "numpy", "opencv-python-headless",
                                                  "onnxruntime", "PyYAML")}
        environment = dict(python=platform.python_version(), os=platform.system(),
                           cpu=platform.processor(), packages=packages)
        revision = MODELS[MEDIUM][1] if model == MEDIUM else "3.1.1"
        tmp.write_text(json.dumps(dict(model=model, split="validation", workers=threads, rows=rows,
                                       environment=environment, revision=revision),
                                  ensure_ascii=False), encoding="utf8")
        tmp.replace(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("view", choices=["template", "photo"])
    parser.add_argument("--workers", type=int)
    args = parser.parse_args()
    run(args.view, args.workers)
