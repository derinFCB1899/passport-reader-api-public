"""Compare full-page Tesseract on three specimens and the seven-field HTTP API on fixed inputs."""

import argparse
import json
import subprocess
import unicodedata
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path

import PIL
from fastapi.testclient import TestClient
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from benchmarks.evaluate import MANIFEST, load_cases
from passport_reader.api import app
from passport_reader.engine import _binary

from .measure import FIELDS, HERE, classify, summarize


FIN_MRZ = ("P<FINVIRTANEN<<MARIA<OLIVIA".ljust(44, "<"),
           "XP82716024FIN7112214F1108213211271<426U<<<04")
FIN = HERE / "holdout" / "samples" / "fin.png"
# Vertical limits measured on the printed specimens, used only for scoring full-page OCR.
# Original page height, top of first row, boundary, bottom of second row.
ROW_BANDS = {"fin.png": (426, 335, 365, 395), "de-2005.jpg": (723, 570, 629, 687),
             "de-2017.jpg": (407, 319, 348, 379)}
ROUTE = "/v1/passports/extract"
OCR_ARGS = ["-l", "eng", "--oem", "1", "--psm", "6"]


def otsu(page):
    """Choose the threshold maximizing between-class variance on the whole page."""
    gray = page.convert("L")
    histogram = gray.histogram()
    total = sum(histogram)
    intensity = sum(level * count for level, count in enumerate(histogram))
    size = subtotal = 0
    best = -1
    threshold = 127
    for level, count in enumerate(histogram):
        size += count
        subtotal += level * count
        if 0 < size < total:
            score = (subtotal * total - intensity * size) ** 2 / (size * (total - size))
            if score > best:
                best, threshold = score, level
    return gray.point(lambda level: 255 if level > threshold else 0)


def double(page):
    return page.resize((page.width * 2, page.height * 2), Image.Resampling.LANCZOS)


# Start each experiment with the original RGB pixels, never the preceding variant.
VARIANTS = {
    "original": lambda page: page,
    "gray": lambda page: page.convert("L"),
    "lanczos_2x": double,
    "otsu": otsu,
    "median_3x3": lambda page: page.filter(ImageFilter.MedianFilter(3)),
    "contrast_1.5": lambda page: ImageEnhance.Contrast(page).enhance(1.5),
    "gray_then_2x": lambda page: double(page.convert("L")),
}


def render(path, transform):
    with Image.open(path) as source:
        page = ImageOps.exif_transpose(source).convert("RGB")
        buffer = BytesIO()
        transform(page).save(buffer, format="PNG")
        return buffer.getvalue()


def edit_distance(ref, text):
    costs = list(range(len(text) + 1))
    for row, a in enumerate(ref, 1):
        new = [row]
        for col, b in enumerate(text, 1):
            new.append(min(costs[col] + 1, new[-1] + 1, costs[col - 1] + (a != b)))
        costs = new
    return costs[-1]


def score_lines(reference, observed):
    errors = [edit_distance(ref, text) for ref, text in zip(reference, observed, strict=True)]
    return {"lines": observed, "edits_by_line": errors, "edits": sum(errors),
            "cer_pct": round(100 * sum(errors) / 88, 2)}


def select_rows(tsv, height, limits):
    """Use fixed row locations on the source page, without looking at decoded text."""
    original_height, top, middle, bottom = limits
    all_rows = defaultdict(str)
    bands = ["", ""]
    for record in tsv.splitlines()[1:]:
        data = record.split("\t", 11)
        if data[0] != "5":
            continue
        word = "".join(data[11].split())
        if not word:
            continue
        all_rows[tuple(data[1:5])] += word
        center = (int(data[7]) + int(data[9]) / 2) * original_height / height
        if top <= center < bottom:
            bands[int(center >= middle)] += word
    return bands, (["", ""] + list(all_rows.values()))[-2:]


def raw_comparison(path, reference):
    if [len(line) for line in reference] != [44, 44]:
        raise ValueError(f"Invalid TD3 reference for {path.name}")
    results = {}
    for name, transform in VARIANTS.items():
        png = render(path, transform)
        run = subprocess.run([_binary(), "stdin", "stdout", *OCR_ARGS, "tsv"], input=png,
                             capture_output=True, timeout=30, check=True)
        with Image.open(BytesIO(png)) as page:
            bands, last_two = select_rows(run.stdout.decode(), page.height, ROW_BANDS[path.name])
        row = results[name] = score_lines(reference, bands)
        row["last_two_edits"] = score_lines(reference, last_two)["edits"]
        row["delta_pp"] = round((row["edits"] - results["original"]["edits"]) * 100 / 88, 2)
        print(path.name, name, row["edits"], row["cer_pct"], row["delta_pp"], flush=True)
    return {"reference": reference, "variants": results}


def raw_specimens():
    german = json.loads((HERE / "mustermann-v2.json").read_text(encoding="utf-8"))
    references = {FIN: FIN_MRZ}
    references.update({HERE / row["file"]: row["expected"]["mrz"] for row in german["cases"]})
    return {path.name: raw_comparison(path, ref) for path, ref in references.items()}


def cases():
    for group, root in (("finland", HERE / "holdout"), ("development", HERE)):
        labels = json.loads((root / "labels.json").read_text(encoding="utf-8"))
        for case in labels["cases"]:
            expected = dict(labels["profiles"][case["profile"]])
            expected.update(dict.fromkeys(case["hidden"]))
            yield group, root / "samples" / case["file"], expected

    yield from synthetic_cases("validation")


def synthetic_cases(split):
    _, records = load_cases(MANIFEST, split)
    for case in records:
        values = case["expected"]
        expected = {key: values[key] for key in FIELDS if key not in ("birth_date", "expiry_date")}
        # The v1 contract follows printed MRZ spelling (as in datasets/generate.py).
        for key in ("given_names", "surname"):
            if expected[key] is not None:
                expected[key] = unicodedata.normalize("NFKD", expected[key]).encode("ascii", "ignore").decode()
        for key, alias in (("birth_date", "date_of_birth"), ("expiry_date", "date_of_expiry")):
            date = values[alias]
            expected[key] = date[2:].replace("-", "") if date else None
        yield split, MANIFEST.parent / case["file"], expected


def evaluate_api(client, samples, transform):
    counts = {"all": Counter()}
    outcomes = {}
    for group, path, expected in samples:
        response = client.post(ROUTE, content=render(path, transform),
                               headers={"Content-Type": "image/png"})
        response.raise_for_status()
        actual = response.json()
        if set(expected) != set(FIELDS) or set(actual) != set(FIELDS):
            raise ValueError(f"Invalid fields for {path.name}")
        scores = {k: classify(expected[k], actual[k]) for k in FIELDS}
        outcomes[path.name] = scores
        counts.setdefault(group, Counter()).update(scores.values())
        counts["all"].update(scores.values())
    return {"scores": {key: summarize(c) for key, c in counts.items()}, "outcomes": outcomes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--raw-only", action="store_true", help="Print only the raw OCR comparison")
    mode.add_argument("--confirm", nargs="+", choices=list(VARIANTS)[1:],
                      help="Run original and preselected candidates on the synthetic test split")
    args = parser.parse_args()
    raw = {} if args.confirm else raw_specimens()
    if args.raw_only:
        return
    samples = list(synthetic_cases("test") if args.confirm else cases())
    names = ("original", *args.confirm) if args.confirm else VARIANTS
    file = "preprocessing-test.json" if args.confirm else "preprocessing.json"
    output = args.output or HERE.parent / "results" / file
    api = {}
    with TestClient(app) as client:
        for name in names:
            result = api[name] = evaluate_api(client, samples, VARIANTS[name])
            scores = result["scores"]["all"]
            baseline = api["original"]["scores"]["all"]
            scores["recall_delta_pp"] = round((scores["correct"] - baseline["correct"])
                                              * 100 / scores["readable"], 2)
            print(name, scores, flush=True)
    version = subprocess.check_output([_binary(), "--version"], text=True).splitlines()[0]
    report = {"ocr": version, "ocr_args": OCR_ARGS, "pillow": PIL.__version__,
              "raw_specimens": raw, "route": ROUTE,
              "files": {path.name: group for group, path, _ in samples}, "api": api}
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
