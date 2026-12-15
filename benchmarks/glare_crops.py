"""Diagnostic only. Compare filters on the same annotated line crops, outside the API."""
from contextlib import ExitStack
import json
from pathlib import Path
import tarfile

import cv2
import numpy as np

from passport_reader.api import decode_image
from passport_reader.config import FAST_ID
from passport_reader.fast_td3 import FastAdapter, WEIGHT_SHA
from passport_reader.glare import enhance
from passport_reader.mrz_geometry import _normalize_light
from .fullpage_holdout import describe
from .fullpage_worker import digest_sources
from .glare_study import empty_glare, OUT, RAW
from .midv_data import (midv_annotations, midv_archive, midv_image, midv_lines, midv_photo_subset,
                        midv_reference, midv_split, rectify_midv)
from .midv_scoring import edit_distance
from .validation80 import ROOT


def measure(reader, views, ref):
    texts = [out[0] for out in reader(views)]
    return [edit_distance(expected, observed) for expected, observed in zip(ref, texts, strict=True)]


def compare(errors):
    scores = {}
    baseline = errors["grayscale"]
    for name, rows in errors.items():
        change = [sum(a) - sum(b) for a, b in zip(baseline, rows, strict=True)]
        total = sum(map(sum, rows))
        scores[name] = dict(edits=total, cer_percent=round(total * 100 / (88 * len(rows)), 2),
                            exact_pairs=sum(sum(row) == 0 for row in rows),
                            exact_lines=sum(row.count(0) for row in rows),
                            fewer_edits=sum(d > 0 for d in change),
                            equal_edits=change.count(0), more_edits=sum(d < 0 for d in change))
    return scores


def main():
    target = OUT / "crops.json"
    if target.exists():
        raise FileExistsError(target)
    baseline = list(map(json.loads, (ROOT / "geometry/test.jsonl").read_bytes().splitlines()))
    indices = empty_glare(baseline)
    if len(indices) != 17 or describe(baseline) != json.loads(Path("results/geometry/test.json").read_bytes())[RAW]:
        raise ValueError("Baseline mismatch")
    reader = FastAdapter(FAST_ID).reader
    filters = dict(grayscale=lambda x: x, local_detail=enhance, blackhat=_normalize_light)
    errors = {key: [] for key in filters}
    with tarfile.open(midv_archive(ROOT, "templates"), "r:") as source:
        meta = midv_annotations(source)
        keys = midv_split(meta)["test"]
        chosen = [keys[i] for i in indices]
        annotations, files = midv_photo_subset(ROOT, source, chosen)
        for key in chosen:
            with ExitStack() as stack:
                image = stack.enter_context(decode_image(files[key], "image/jpeg"))
                size = stack.enter_context(midv_image(source, key)).size
                page = stack.enter_context(rectify_midv(image, annotations[key], size))
                strips = [cv2.resize(np.asarray(stack.enter_context(line).convert("L")),
                                     (640, 32), interpolation=cv2.INTER_AREA)
                          for line in midv_lines(page, meta[key])]
                for name, transform in filters.items():
                    errors[name].append(measure(reader, [transform(v) for v in strips], midv_reference(meta[key])))
    result = dict(n=len(indices), characters=88 * len(indices), reader_digest=digest_sources(),
                  weights_sha256=WEIGHT_SHA, annotated_crops=True, scores=compare(errors))
    OUT.mkdir(exist_ok=True, parents=True)
    with target.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(result["scores"])


if __name__ == "__main__":
    main()
