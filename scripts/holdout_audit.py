"""Post-hoc check of the four mismatching documents. Never changes the test scores."""
import io
import json
import tarfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from benchmarks.hf_mrz import make_fastmrz
from benchmarks.midv_data import (midv_annotations, midv_archive, midv_image, midv_lines, midv_photo_subset,
                                  midv_reference, midv_regions, midv_split, rectify_midv)
from benchmarks.midv_scoring import edit_distance
from benchmarks.validation80 import ROOT

PAIR = ("lva_passport/70", "lva_passport/72")
FIELDS = ("number", "surname", "name")


def ink(page):
    gray = np.asarray(page.convert("L"))
    return cv2.subtract(cv2.GaussianBlur(gray, (0, 0), 9), gray)


def compare_patches(page, template, record):
    """Maximum normalized correlation within 50 px of each template field."""
    frame, ref = ink(page), ink(template)
    scores = {}
    for name in FIELDS:
        shape = midv_regions(record)[name]["shape_attributes"]
        x, y, w, h = (shape[k] for k in ("x", "y", "width", "height"))
        box = ref[y:y+h, x:x+w]
        area = frame[max(0, y-50):y+h+50, max(0, x-50):x+w+50]
        scores[name] = round(float(cv2.matchTemplate(area, box, cv2.TM_CCOEFF_NORMED).max()), 3)
    return scores


def main():
    cv2.setNumThreads(1)
    reader = make_fastmrz()
    rows = [json.loads(line) for line in (ROOT / "frozen298/raw.jsonl").read_bytes().splitlines()]
    if len(rows) != 298:
        raise ValueError("Run after the complete seven-field test")
    report = {}
    with tarfile.open(midv_archive(ROOT, "templates"), "r:") as source:
        meta = midv_annotations(source)
        keys = midv_split(meta)["test"]
        selected = [keys[r["index"]] for r in rows if "wrong" in r["codes"].values()]
        photos, files = midv_photo_subset(ROOT, source, selected)
        for key in selected:
            with Image.open(io.BytesIO(files[key])) as jpeg, midv_image(source, key) as template:
                page = rectify_midv(ImageOps.exif_transpose(jpeg).convert("RGB"), photos[key], template.size)
            with page:
                text = reader(midv_lines(page, meta[key]))
                comparisons = {}
                for ref in PAIR if key in PAIR else (key,):
                    edits = sum(edit_distance(t, s) for t, s in zip(text, midv_reference(meta[ref]), strict=True))
                    comparisons[ref] = dict(edits=edits)
                    if key in PAIR:
                        with midv_image(source, ref) as template:
                            comparisons[ref]["correlation"] = compare_patches(page, template, meta[ref])
                report[key] = comparisons
    path = Path("results/holdout298/reference-audit.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
