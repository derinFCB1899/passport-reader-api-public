"""Inspect where a VLM read of the fixed fictional development worksheet loses evidence."""

import argparse
import json
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from passport_reader.config import EXPERIMENTS, Settings
from passport_reader.vlm import QwenAdapter, parse_reply


ROOT = Path(__file__).resolve().parent.parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", choices=EXPERIMENTS, default="qwen3-vl-2b")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    cases = json.loads((ROOT / "datasets/manifest.json").read_bytes())["cases"]
    example = next(c for c in cases if c["file"] == "samples/dev-a-clean.png")
    model = QwenAdapter(args.model, Settings.from_env())
    passes = []

    def inspected(text, keys):
        accepted = parse_reply(text, keys)
        # Inspect formatting failures without changing the production parser.
        stripped = text.strip()
        fenced = stripped.startswith(chr(96) * 3) and stripped.endswith(chr(96) * 3)
        candidate = "\n".join(stripped.splitlines()[1:-1]) if fenced else stripped
        try:
            decoded = json.loads(candidate)
        except (ValueError, RecursionError):
            decoded = None
        is_object = isinstance(decoded, dict)
        record = decoded if is_object else {}
        lines = record.get("mrz")
        passes.append({"pass": len(passes) + 1, "reply_characters": len(text),
                       "markdown_fenced": fenced, "json_object_after_removing_outer_fence": is_object,
                       "key_set_matches": is_object and set(record) == set(keys),
                       "mrz_line_lengths": [len(v) for v in lines] if isinstance(lines, list)
                       and all(isinstance(v, str) for v in lines) else None,
                       "verbatim_matches_to_ground_truth_before_policy": [
                           k for k in keys if k != "mrz" and record.get(k) == example["expected"].get(k)
                           and record.get(k) is not None],
                       "production_parser_accepted": bool(accepted)})
        return accepted

    with patch("passport_reader.vlm.parse_reply", side_effect=inspected):
        with Image.open(ROOT / "datasets" / example["file"]) as page:
            observations = model.observe(page.convert("RGB"))
    report = {"fixture": example["file"], "fixture_sha256": example["sha256"], "split": "development",
              "model": model.info.model_dump(), "runtime": model.runtime(), "passes": passes,
              "agreed_mrz": bool(observations.mrz), "confirmed_visual_fields": sorted(observations.visual_confirmed)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
