"""Assess what each evidence source contributes on synthetic validation images."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageOps

from passport_reader.ocr import TesseractAdapter
from passport_reader.reliability import Observations, resolve

from .evaluate import MANIFEST, inventory, load_cases, sha
from .metrics import classify, score


def evaluate(manifest_path):
    adapter = TesseractAdapter(model_id="tesseract-td3")
    dataset, cases = load_cases(manifest_path, "validation")
    observations = {"visual_only": [], "mrz_only": [], "combined": []}
    for case in cases:
        with Image.open(manifest_path.parent / case["file"]) as source:
            observed = adapter.observe(ImageOps.exif_transpose(source).convert("RGB"))
        views = {
            "visual_only": Observations(visual=observed.visual, visual_confirmed=observed.visual_confirmed),
            "mrz_only": Observations(mrz=observed.mrz, agreed_mrz_fields=observed.agreed_mrz_fields,
                                     agreed_mrz_checks=observed.agreed_mrz_checks),
            "combined": observed,
        }
        for policy, evidence in views.items():
            body = resolve(evidence, adapter.info, 0).model_dump(mode="json")
            actual = {**body["data"], "document_type": body["document_type"]}
            observations[policy].append({
                **case, "actual": actual,
                "sources": {k: v["sources"] for k, v in body["validation"]["fields"].items()},
                "outcomes": {k: classify(k, case["expected"][k], value) for k, value in actual.items()},
            })
    return {"measured_at_utc": datetime.now(timezone.utc).isoformat(), "model": adapter.info.model_dump(),
            "environment": inventory("tesseract-td3"),
            "dataset": {"version": dataset, "manifest_sha256": sha(manifest_path), "split": "validation"},
            "policies": {name: {**score(cases), "cases": cases} for name, cases in observations.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = evaluate(args.manifest)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({name: item["overall"] for name, item in result["policies"].items()}, indent=2))
