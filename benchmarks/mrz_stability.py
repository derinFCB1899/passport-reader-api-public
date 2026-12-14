"""Exploratory abstention rule for FastMRZ on three resizings of each pilot crop."""

import csv
from pathlib import Path

from .hf_mrz import make_fastmrz
from .midv_data import prepare_midv
from .midv_scoring import MRZ_FIELDS, _mrz_fields, score_mrz


def agreement(predictions):
    if len(predictions) < 2:
        raise ValueError("At least two predictions are required")
    return {key: predictions[0][key] if all(p[key] == predictions[0][key] for p in predictions) else None
            for key in MRZ_FIELDS}


def run(cases):
    import cv2

    readers = [make_fastmrz(mode) for mode in (cv2.INTER_AREA, cv2.INTER_LINEAR, cv2.INTER_CUBIC)]
    rows = []
    for case in cases:
        pairs = [read(case["lines"]) for read in readers]
        fields = [_mrz_fields(*pair)[0] for pair in pairs]
        accepted = agreement(fields)
        expected = score_mrz(case["reference"], pairs[0])["expected"]
        for rule, prediction in (("area", fields[0]), ("agreement", accepted)):
            rows.append(dict(rule=rule, view=case["view"], expected=expected, actual=prediction))
    return rows


def summarize(rows):
    for view in ("template", "photo"):
        for rule in ("area", "agreement"):
            group = [r for r in rows if r["view"] == view and r["rule"] == rule]
            correct = wrong = missed = 0
            for r in group:
                for key, expected in r["expected"].items():
                    if expected is None:
                        continue
                    value = r["actual"][key]
                    if value is None:
                        missed += 1
                    elif value == expected:
                        correct += 1
                    else:
                        wrong += 1
            yield dict(view=view, rule=rule, n=len(group), correct=correct, wrong=wrong, missed=missed,
                       all_seven=sum(r["actual"] == r["expected"] and None not in r["expected"].values()
                                     for r in group))


if __name__ == "__main__":
    table = list(summarize(run(prepare_midv(Path("private/midv2020"), "pilot", photos=True))))
    target = Path("results/fastmrz-stability.csv")
    target.parent.mkdir(exist_ok=True)
    with target.open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=table[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    print(table)
