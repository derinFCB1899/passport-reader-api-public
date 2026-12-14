"""Verify and publish aggregate results from three local GGUF runs only."""

import json
from pathlib import Path

from benchmarks.fullpage import full_pages, export_pages, visual_diagnostic
from benchmarks.page_gguf import WEIGHTS


def report():
    data = Path("private/midv2020")
    out = Path("results/fullpage-gguf")
    source = data / "fullpage-gguf"
    cases = full_pages(data)
    refs = [{k: v for k, v in c.items() if k != "page"} for c in cases]
    if len(refs) != 40 or len({r["key"] for r in refs}) != 20:
        raise ValueError("Incomplete paired pilot")
    runs = {}
    for model, weights in WEIGHTS.items():
        record = json.loads((source / f"{model}.json").read_text(encoding="utf8"))
        if record["config"]["inputs"] != refs or record["config"]["version"][:4] != list(weights):
            raise ValueError(f"Image, reference or model mismatch for {model}")
        runs[model] = record
    table, _ = export_pages(runs, out)
    audit = visual_diagnostic(runs, data, out)
    for item, alt in zip(table, audit, strict=True):
        if (item["total"] != 140 or item["n"] != 20 or item["correct"] != alt["strict"]
                or item["correct_in_rejected"] != alt["correct_in_rejected"]
                or sum(item[k] for k in ("correct","wrong","empty","invalid")) != item["total"]):
            raise ValueError("Inconsistent counts")
    return table, audit


if __name__ == "__main__":
    print(report())
