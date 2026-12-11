"""Summarize complete runs on identical images, with a per-field figure."""

import argparse
import json
from collections import Counter
from pathlib import Path

from .metrics import FIELDS, IDENTITY_FIELDS, score


def percent(value):
    return "—" if value is None else f"{100 * value:.1f}%"


def number(value):
    return "—" if value is None else f"{value:,.1f}"


def run_name(report):
    config = report["configuration"]
    if config == "tesseract-td3":
        weights = report["model"]["revision"].partition("eng-sha256=")[2]
        return {"7d4322bd": "Tesseract fast", "8280aed0": "Tesseract best"}.get(weights[:8], "Tesseract " + weights[:8])
    runtime = report["environment"].get("loaded_runtime") or {}
    precision = runtime.get("precision") or report["environment"]["requested_settings"]["PASSPORT_PRECISION"]
    precision = {"torch.float16": "FP16", "torch.bfloat16": "BF16", "torch.float32": "FP32", "nf4": "NF4"}.get(precision, precision)
    return f"{config} ({precision or 'auto'})"


def field_chart(reports, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    fig, ax = plt.subplots(figsize=(max(6.4, 1.85 * len(reports) + 2.4), 6.7), layout="constrained")
    values = np.array([[r["by_field"][field]["recall"] for r in reports] for field in FIELDS], dtype=float)
    chart = ax.imshow(values, vmin=0, vmax=1, cmap="Blues", aspect="auto")
    ax.set_xticks(range(len(reports)), [run_name(r).replace(" (", "\n(") for r in reports])
    ax.tick_params(top=True, labeltop=True, bottom=False, labelbottom=False, length=0, pad=8)
    ax.set_yticks(range(len(FIELDS)), [field.replace("_", " ").capitalize() if field != "mrz" else "Full MRZ" for field in FIELDS])
    for i, field in enumerate(FIELDS):
        for j, report in enumerate(reports):
            row = report["by_field"][field]
            label = f"{row['exact'] + row['normalized_only']} / {row['eligible']}"
            ax.text(j, i, label, ha="center", va="center", color="white" if values[i, j] > .63 else "#142234")
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.suptitle("Correct extractions per readable field", fontsize=16, fontweight="bold")
    bar = fig.colorbar(chart, ax=ax, shrink=.75, pad=.045)
    bar.set_label("Normalized recall")
    data = reports[0]["dataset"]
    fig.supxlabel(f"{data['images']} images · {data['source_groups']} source groups · {data['split']} split", fontsize=10)
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def seven_field_report(reports):
    """Rescore the recorded /extract responses on just the requested identity fields."""
    dataset = reports[0]["dataset"]
    if any(r["dataset"] != dataset or len(r["cases"]) != dataset["images"] for r in reports):
        raise ValueError("Expected complete reports on the same dataset")
    rows = [(run_name(r), score(r["cases"], keys=IDENTITY_FIELDS)) for r in reports]
    lines = [
        "# Seven identity fields from `POST /extract`", "",
        f"The `{dataset['version']}` {dataset['split']} split has {dataset['images']} images "
        f"from {dataset['source_groups']} source groups. Related images can share an identity.",
        "",
        "Each row counts seven decisions per image. Precision is the share of returned values "
        "that are correct. Recall is the share of readable values recovered correctly. "
        "A dash means the denominator is zero. A null on a readable field counts as a miss.",
        "",
        "| Configuration | Correct / readable | Returned | Precision | Recall | Wrong values | Misses | Unsupported fills / unavailable |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, summary in rows:
        m = summary["overall"]
        lines.append(f"| {name} | {m['exact'] + m['normalized_only']}/{m['eligible']} | {m['returned']} "
                     f"| {percent(m['precision'])} | {percent(m['recall'])} | {m['wrong']} | {m['missed']} "
                     f"| {m['unsupported_fill']}/{m['unavailable']} |")
    lines += ["", "## Correct values per readable field", "",
              "| Field | " + " | ".join(name for name, _ in rows) + " |",
              "| --- |" + " ---: |" * len(rows)]
    for key in IDENTITY_FIELDS:
        cells = []
        for _, summary in rows:
            field = summary["by_field"][key]
            cells.append(f"{field['exact'] + field['normalized_only']}/{field['eligible']}")
        lines.append(f"| `{key}` | " + " | ".join(cells) + " |")
    lines += ["", "Names preserve accents during scoring. Reported dates use the full ISO year. "
              "Results apply to the complete extraction and validation process. "
              "A model can read characters that the service ultimately withholds.", ""]
    return "\n".join(lines)


def comparison(reports):
    dataset = reports[0]["dataset"]
    if any(r["dataset"] != dataset for r in reports[1:]):
        raise ValueError("Comparison requires identical manifest, split, image count and groups")
    lines = ["# Extraction benchmark", "",
             f"The {dataset['split']} split of `{dataset['version']}` contains {dataset['images']} "
             f"images from {dataset['source_groups']} source groups. Each image contributes twelve decisions.", "",
             "| Configuration | Correct / eligible | Precision | Recall | F1 | Coverage | Wrong visible | Fills / unavailable | Whole images correct |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in reports:
        m = r["overall"]
        lines.append(f"| {run_name(r)} | {m['exact'] + m['normalized_only']} / {m['eligible']} | {percent(m['precision'])} | "
                     f"{percent(m['recall'])} | {percent(m['f1'])} | {percent(m['coverage'])} | {m['wrong']} | "
                     f"{m['unsupported_fill']} / {m['unavailable']} | {r['full_documents']} / {dataset['images']} |")
    lines += ["", "![Normalized field recall](field-performance.png)", "", "## Hardware and timing", "",
              "| Configuration | OS / CPU | Installed GPU | Median API ms | First request ms | Peak process-tree RSS MiB | Peak CUDA allocated MiB |",
              "| --- | --- | --- | ---: | ---: | ---: | ---: |"]
    for r in reports:
        env, p = r["environment"], r["performance"]
        lines.append(f"| {run_name(r)} | {env['platform']} / {env['cpu']} | {env['gpu_inventory'] or 'Unmeasured'} | "
                     f"{number(p['median_request_ms'])} | {number(p['first_request_ms'])} | "
                     f"{number(p['peak_sampled_process_tree_rss_mib'])} | {number(p['peak_cuda_allocated_mib'])} |")
    lines += ["", "Tesseract uses CPU inference. Peak RSS includes OCR children. Timings cover one in-process API call per image. "
              "Consult the machine and package inventory in each JSON for comparisons across hosts.", "",
              "## Coverage and selective accuracy", "",
              "| Configuration | Acceptance policy | Eligible coverage | Precision on returned fields | Returned |",
              "| --- | --- | ---: | ---: | ---: |"]
    for r in reports:
        for policy, m in r["selective"].items():
            lines.append(f"| {run_name(r)} | {policy.replace('_', ' ')} | {percent(m['coverage'])} | "
                         f"{percent(m['precision'])} | {m['returned']} |")
    lines += ["", "## Outcomes by capture condition", "",
              "| Configuration | Condition | Correct / eligible | Wrong visible | Visible missed | Unsupported fills |",
              "| --- | --- | ---: | ---: | ---: | ---: |"]
    for r in reports:
        for condition, m in sorted(r["by_condition"].items()):
            lines.append(f"| {run_name(r)} | {condition.replace('_', ' ')} | "
                         f"{m['exact'] + m['normalized_only']} / {m['eligible']} | {m['wrong']} | {m['missed']} | {m['unsupported_fill']} |")
    lines += ["", "## Examples for the interview", ""]
    for r in reports:
        passport_cases = [case for case in r["cases"] if case["expected"]["document_type"] == "passport"]
        if not passport_cases:
            continue
        for name, measure in [
                ("Most correct readable fields", lambda c: sum(o in {"exact", "normalized_only"} for o in c["outcomes"].values())),
                ("Most incorrect accepted or missed visible fields", lambda c: sum(o in {"wrong", "unsupported_fill", "missed"} for o in c["outcomes"].values()))]:
            case = max(passport_cases, key=measure)
            counts = Counter(case["outcomes"].values())
            errors = [field.replace("_", " ") for field, outcome in case["outcomes"].items() if outcome in {"wrong", "unsupported_fill"}]
            lines.append(f"- {run_name(r)}, {name.lower()}. `{case['file']}` returned {counts['exact'] + counts['normalized_only']} "
                         f"correct values, missed {counts['missed']} readable fields and incorrectly accepted "
                         f"{counts['wrong'] + counts['unsupported_fill']} values" + (f" ({', '.join(errors)})" if errors else "") + ".")
    lines += ["", "Ties in the examples use manifest order. Repeated variants are correlated. All field counts, expected values, "
              "model decisions and resource measurements appear in the input JSON files.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs="+")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    reports = [json.loads(path.read_text(encoding="utf-8")) for path in args.reports]
    complete = [r for r in reports if r.get("run_status", "completed") == "completed"]
    incomplete = [r for r in reports if r.get("run_status") in ("failed", "incomplete")]
    report = comparison(complete) if complete else "# Extraction benchmark\n\nNo complete runs were supplied.\n"
    if incomplete:
        report += "\n## Incomplete experiments\n\n"
        for r in incomplete:
            failure = r["failure"]
            report += (f"- {r['configuration']}, {r['run_status']}. Completed {r.get('completed_images', 0)} images. "
                       f"Failure type: `{failure['error_type']}`, HTTP status: {failure.get('http_status') or 'unavailable'}.\n")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if complete:
        (args.output_dir / "seven-fields.md").write_text(seven_field_report(complete), encoding="utf-8")
        field_chart(complete, args.output_dir / "field-performance.png")
    (args.output_dir / "comparison.md").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
