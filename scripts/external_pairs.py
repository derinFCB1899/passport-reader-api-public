"""Descriptive camera-pair audit after the frozen MIDV-500 run. No OCR or model changes."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path

from benchmarks.external_fetch import GROUPS, ROOT, SCENES

OUT = Path("results/external500")


def audit(rows):
    pairs = {(r["group"], r["scene"]): r["codes"] for r in rows if r["status"] == 200}
    if len(rows) != len(pairs) or set(pairs) != set(product(GROUPS, SCENES)):
        raise ValueError("Expected exactly one success per planned frame")

    def state(codes):
        if len(codes) != 7:
            raise ValueError("Unexpected number of fields")
        outcomes = set(codes.values())
        return "complete" if outcomes == {"correct"} else "empty" if outcomes == {"empty"} else "other"

    primary = Counter()
    for group, condition in product(GROUPS, "TKHC"):
        states = [state(pairs[group, condition + camera]) for camera in "AS"]
        if "other" in states:
            raise ValueError("The paired summary requires complete or empty responses")
        primary[str(states.count("complete"))] += 1
    return dict(complete_views_per_primary_pair=primary,
                by_scene={scene: Counter(state(pairs[group, scene]) for group in GROUPS) for scene in SCENES},
                mismatches=Counter(k for row in rows for k, value in row["codes"].items() if value == "wrong"))


def run(*, replay=False):
    work = ROOT / "replay" if replay else ROOT
    output = work if replay else OUT
    result = audit([json.loads(row) for row in (work / "outcomes.jsonl").read_bytes().splitlines()])
    summary = json.loads((output / "scores.json").read_bytes())
    counts = result["complete_views_per_primary_pair"]
    if counts["1"] + 2 * counts["2"] != summary["primary"]["documents"]["complete"]:
        raise ValueError("Inconsistent primary result")
    with (output / "pairs.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="Analyze private/external/replay")
    run(replay=parser.parse_args().replay)
