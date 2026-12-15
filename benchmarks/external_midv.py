"""Frozen external test on MIDV-500. No crop, orientation hint or labels reach the API."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from statistics import mean
import tarfile
from time import perf_counter
import zipfile

import httpx
import numpy as np
from PIL import Image

from .external_fetch import EXCLUDED, FRAME, GROUPS, MIDV, ROOT, SCENES, Remote, frame, labels, template
from .fullpage_worker import ROUTES, digest_references, digest_sources, fingerprint, worker_client
from .fullpage_validation import summarize
from .midv_data import PASSPORTS, midv_annotations, midv_reference
from .midv_scoring import MRZ_FIELDS, score_mrz

DEST = Path("results/external500")
ROUTE = ROUTES[0]
BASE = Path("results/glare/comparison.json")
SEED = 20261215
BOOTSTRAP_SAMPLES = 10_000
FRAME_COUNT = len(GROUPS) * len(SCENES)


def ref_ids(record):
    return (record["passport_number"], (record["surname"], record["given_names"], record["birth_date"]))


def check_disjoint(refs, numbers, identities):
    numbers, identities = set(numbers), set(identities)
    for key, ref in refs.items():
        number, identity = ref_ids(ref)
        if not all(ref.get(f) for f in MRZ_FIELDS) or number in numbers or identity in identities:
            raise ValueError(f"Missing reference or repeated document/person in {key}")
        numbers.add(number)
        identities.add(identity)


def references():
    numbers, identities = set(), set()
    with tarfile.open("private/midv2020/templates.tar", "r:") as source:
        previous = [midv_reference(record) for key, record in midv_annotations(source).items()
                    if key.split("/")[0] in PASSPORTS]
    if len(previous) != 400:
        raise ValueError("Missing MIDV-2020 references")
    for upper, lower in previous:
        numbers.add(lower[:9].rstrip("<"))
        family, _, given = upper[5:].rstrip("<").partition("<<")
        identities.add((family.replace("<", " "), given.replace("<", " "), lower[13:19]))
    for folder in ("evaluation", "evaluation/holdout"):
        for old in json.loads((Path(folder) / "labels.json").read_bytes())["profiles"].values():
            number, identity = ref_ids(old)
            numbers.add(number)
            identities.add(identity)
    for case in json.loads(Path("datasets/manifest.json").read_bytes())["cases"]:
        old = case["expected"]
        if old.get("passport_number"):
            numbers.add(old["passport_number"])
        if all(old.get(k) for k in ("surname", "given_names", "date_of_birth")):
            identities.add((old["surname"], old["given_names"], old["date_of_birth"].replace("-", "")[2:]))
    refs = {}
    for key in (*GROUPS, *EXCLUDED):
        with zipfile.ZipFile(Remote(MIDV, template(key) + ".zip")) as archive:
            lines = labels(archive, key)
        try:
            fields = score_mrz(lines, lines)["expected"]
        except ValueError:
            if key in GROUPS:
                raise
            continue
        if key not in GROUPS:
            raise ValueError("Unexpected eligible passport")
        refs[key] = fields
    if tuple(refs) != GROUPS:
        raise ValueError("Unexpected cohort")
    check_disjoint(refs, numbers, identities)
    return refs


def png(payload):
    with Image.open(io.BytesIO(payload), formats=["TIFF"]) as image:
        if image.width * image.height > 16_000_000 or image.mode != "RGB" or image.n_frames != 1:
            raise ValueError("Unexpected frame")
        data = io.BytesIO()
        image.save(data, format="PNG", compress_level=1)
        with Image.open(io.BytesIO(data.getvalue())) as decoded:
            if image.size != decoded.size or image.tobytes() != decoded.tobytes():
                raise ValueError("Lossy conversion")
        return data.getvalue()


def inputs():
    for group in GROUPS:
        with zipfile.ZipFile(Remote(MIDV, template(group) + ".zip")) as archive:
            for scene in SCENES:
                yield group, scene, frame(archive, group, scene)


def measure(client, data, expected):
    started = perf_counter()
    codes = {}
    try:
        response = client.post(ROUTE, content=data, headers={"Content-Type": "image/png"})
        status = response.status_code
    except httpx.HTTPError:
        status = 0
    elapsed = (perf_counter() - started) * 1000
    if status == 200:
        answer = response.json()
        if set(answer) != set(MRZ_FIELDS):
            raise ValueError("Unexpected response")
        codes = {key: "empty" if answer[key] is None else "correct" if answer[key] == expected[key]
                 else "wrong" for key in MRZ_FIELDS}
    return dict(status=status, codes=codes, elapsed_ms=elapsed)


def counts(rows):
    stats = summarize(rows)
    stats.update(n=len(rows), mean_ms=round(mean(r["elapsed_ms"] for r in rows), 2))
    stats["expected"] = len(MRZ_FIELDS) * len(rows)
    stats["failed_fields"] = stats["expected"] - sum(stats["totals"].values())
    stats["accuracy_percent"] = round(100 * stats["totals"]["correct"] / stats["expected"], 2)
    stats["above_90"] = 10 * stats["totals"]["correct"] > 9 * stats["expected"]
    return stats


def analysis(rows):
    """Resample documents. Retain all repeated views of a document together."""
    by_document = {g: counts([r for r in rows if r["group"] == g]) for g in GROUPS}
    sizes = [v["n"] for v in by_document.values()]
    if len(set(sizes)) != 1:
        raise ValueError("Unbalanced scene counts")
    totals = np.array([v["totals"]["correct"] for v in by_document.values()])
    rng = np.random.default_rng(SEED)
    draws = rng.choice(totals, size=(BOOTSTRAP_SAMPLES, len(totals)), replace=True).sum(axis=1)
    result = counts(rows)
    result["cluster_bootstrap_95_percent"] = np.percentile(
        100 * draws / result["expected"], [2.5, 97.5]).round(2).tolist()
    result["per_document_correct"] = {g: v["totals"]["correct"] for g, v in by_document.items()}
    result["per_condition"] = {prefix: counts([r for r in rows if r["scene"].startswith(prefix)])
                               for prefix in sorted({r["scene"][0] for r in rows})}
    return result


def study_summary(rows):
    """Calculate the predeclared views of one complete, ordered run."""
    if [(r["group"], r["scene"]) for r in rows] != [(g, s) for g in GROUPS for s in SCENES]:
        raise ValueError("Missing, duplicated or reordered study frame")
    cohorts = {"primary": [r for r in rows if r["scene"][0] != "P"],
               "partial": [r for r in rows if r["scene"][0] == "P"], "all": rows}
    summary = {key: analysis(items) for key, items in cohorts.items()}
    summary["primary"]["by_country_exposure"] = {
        label: counts([r for r in cohorts["primary"]
                       if (template(r["group"])[3:] in PASSPORTS) == seen])
        for label, seen in (("in_midv2020", True), ("outside_midv2020", False))
    }
    return summary


def run(*, replay=False):
    # Keep a replay and its checkpoints isolated from the published measurements.
    work = ROOT / "replay" if replay else ROOT
    output = work if replay else DEST
    target = output / "scores.json"
    if target.exists():
        raise FileExistsError(target)
    config = fingerprint()
    previous = json.loads(BASE.read_bytes())
    if any(v != previous[k] for k, v in config.items()):
        raise ValueError("Reader or dependencies changed since glare replay")
    refs = references()
    hashes = [(g, scene, hashlib.sha256(data).hexdigest()) for g, scene, data in inputs()]
    if len(hashes) != FRAME_COUNT or len({r[2] for r in hashes}) != FRAME_COUNT:
        raise ValueError("Missing or duplicate frame")
    config.update(dataset="MIDV-500, Zenodo 18504926", groups=list(GROUPS), scenes=list(SCENES),
                  frame=FRAME, endpoint=ROUTE, seed=SEED, bootstrap_samples=BOOTSTRAP_SAMPLES,
                  reference_digest=digest_references(refs),
                  tiff_digest=hashlib.sha256(json.dumps(hashes).encode()).hexdigest(),
                  protocol_digest=hashlib.sha256((DEST / "protocol.md").read_bytes().replace(b"\r\n", b"\n")).hexdigest())
    if replay and json.loads((DEST / "frozen.json").read_bytes()) != config:
        raise ValueError("Replay differs from the published protocol, images or references")
    output.mkdir(parents=True, exist_ok=True)
    frozen = output / "frozen.json"
    if frozen.exists():
        if json.loads(frozen.read_bytes()) != config:
            raise ValueError("Frozen manifest mismatch")
    else:
        with frozen.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(config, indent=2) + "\n")
    log = work / "outcomes.jsonl"
    rows = list(map(json.loads, log.read_bytes().splitlines())) if log.exists() else []
    if [(r["group"], r["scene"]) for r in rows] != [r[:2] for r in hashes[:len(rows)]]:
        raise ValueError("Checkpoint does not match the frozen plan")
    with worker_client(timeout=120) as client:
        with log.open("a", encoding="utf-8") as stream:
            for i, (group, scene, raw) in enumerate(inputs()):
                if i < len(rows):
                    continue
                if hashlib.sha256(raw).hexdigest() != hashes[i][2]:
                    raise ValueError("Changed frame")
                result = measure(client, png(raw), refs[group])
                result.update(group=group, scene=scene)
                rows.append(result)
                stream.write(json.dumps(result) + "\n")
                stream.flush()
                if len(rows) % 10 == 0:
                    print(len(rows), "of", FRAME_COUNT, "requests complete", flush=True)
    if len(rows) != FRAME_COUNT or digest_sources() != config["reader_digest"]:
        raise ValueError("Incomplete run or reader changed")
    summary = study_summary(rows)
    with target.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(summary, indent=2) + "\n")
    for key, stats in summary.items():
        print(key, stats["totals"], stats["accuracy_percent"], stats["http"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="Write a repeat under private/external/replay")
    run(replay=parser.parse_args().replay)
