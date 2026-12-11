"""Score annotated example images against the local reader or its running HTTP API."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image


HERE = Path(__file__).resolve().parent
FIELDS = ("given_names", "surname", "passport_number", "nationality", "birth_date", "sex", "expiry_date")
OUTCOMES = ("correct", "wrong", "missed_readable", "correct_null", "filled_unreadable")


def classify(expected, actual):
    if expected is None:
        return "correct_null" if actual is None else "filled_unreadable"
    if actual is None:
        return "missed_readable"
    return "correct" if actual == expected else "wrong"


def summarize(counts):
    values = {key: counts.get(key, 0) for key in OUTCOMES}
    answered_readable = values["correct"] + values["wrong"]
    readable = answered_readable + values["missed_readable"]
    returned = answered_readable + values["filled_unreadable"]
    unavailable = values["correct_null"] + values["filled_unreadable"]

    def ratio(numerator, denominator):
        return round(numerator / denominator, 4) if denominator else None

    return {
        **values,
        "readable": readable,
        "unreadable_or_absent": unavailable,
        "returned": returned,
        "precision": ratio(values["correct"], returned),
        "readable_recall": ratio(values["correct"], readable),
        "readable_coverage": ratio(answered_readable, readable),
        "unsafe_fill_rate": ratio(values["filled_unreadable"], unavailable),
    }


def predict(path, url):
    if url:
        media_type = {"jpg": "image/jpeg", "png": "image/png"}[path.suffix[1:]]
        request = Request(url, path.read_bytes(), {"Content-Type": media_type}, method="POST")
        with urlopen(request, timeout=90) as response:
            return json.load(response)
    from passport_reader.engine import extract

    with Image.open(path) as image:
        return extract(image)


def evaluate(url=None, labels_path=HERE / "labels.json"):
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    totals = Counter()
    fields = defaultdict(Counter)
    groups = defaultdict(Counter)
    samples = []
    for case in labels["cases"]:
        name = case["file"]
        expected = dict(labels["profiles"][case["profile"]])
        for key in case["hidden"]:
            expected[key] = None
        actual = predict(labels_path.parent / "samples" / name, url)
        if set(expected) != set(FIELDS) or not isinstance(actual, dict) or set(actual) != set(FIELDS):
            raise ValueError(f"{name}: expected all seven keys in labels and predictions")
        by_case = Counter()
        for key in FIELDS:
            if actual[key] is not None and not isinstance(actual[key], str):
                raise ValueError(f"{name}: invalid JSON value for {key}")
            outcome = classify(expected[key], actual[key])
            by_case[outcome] += 1
            fields[key][outcome] += 1
        totals.update(by_case)
        groups[case["group"]].update(by_case)
        samples.append({"file": name, "actual": actual, "scores": summarize(by_case)})
    return {
        "mode": "http" if url else "engine",
        "sample_count": len(samples),
        "overall": summarize(totals),
        "by_group": {key: summarize(counts) for key, counts in groups.items()},
        "by_field": {key: summarize(fields[key]) for key in FIELDS},
        "cases": samples,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="Full POST URL; default runs the local extraction engine")
    parser.add_argument("--labels", type=Path, default=HERE / "labels.json", help="Dataset label file")
    parser.add_argument("--output", type=Path, help="Write a full UTF-8 JSON report")
    args = parser.parse_args()
    report = evaluate(args.url, args.labels)
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(encoded + "\n", encoding="utf-8")
        print(json.dumps(report["overall"], indent=2))
    else:
        print(encoded)


if __name__ == "__main__":
    main()
