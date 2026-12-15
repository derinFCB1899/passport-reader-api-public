"""Replay the two known MIDV photo sets. Preserve the original independent test."""
import hashlib
import json
import platform
import tarfile
from pathlib import Path
from statistics import mean

from .fullpage_worker import (ROUTES, digest_references, digest_sources, fingerprint,
                              require_worker, worker_client)
from .fullpage_holdout import WORK, describe, photos, split_references
from .fullpage_validation import measure_one
from .midv_data import midv_archive, midv_annotations, midv_split, midv_reference, photo_condition
from .midv_scoring import MRZ_FIELDS, score_mrz
from .validation80 import ROOT

OUTPUT = Path("results/geometry")
CACHE = ROOT / "geometry"
ROUTE = ROUTES[0]


def paired_changes(old, new):
    if len(old) != len(new) or any(a["index"] != b["index"] or a["country"] != b["country"]
                                   or a["condition"] != b["condition"] for a, b in zip(old, new)):
        raise ValueError("Unpaired results")
    transitions = {}
    recovered = []
    for a, b in zip(old, new):
        for k in MRZ_FIELDS:
            change = a["codes"].get(k, "failed") + "_to_" + b["codes"].get(k, "failed")
            transitions[change] = transitions.get(change, 0) + 1
        if set(a["codes"].values()) == {"empty"} and set(b["codes"].values()) == {"correct"}:
            recovered.append(a["condition"])
    return dict(fields=transitions, recovered={c: recovered.count(c) for c in sorted(set(recovered))},
                previous_mean_ms=round(mean(r["elapsed_ms"] for r in old), 2))


def evaluate(client, source, split, refs, previous):
    result = OUTPUT / (split + ".json")
    digest = hashlib.sha256()
    for _, image in photos(source, list(refs)):
        digest.update(hashlib.sha256(image).digest())
    manifest = dict(n=len(refs), transport="loopback", os=platform.system(),
                    cpu=platform.processor(), python=platform.python_version(),
                    jpeg_digest=digest.hexdigest(), dataset=previous["dataset"],
                    reference_digest=digest_references(refs), **fingerprint())
    if any(previous[k] != v for k, v in manifest.items() if k in previous and k != "reader_digest"):
        raise RuntimeError("Images, labels or environment differ from baseline")
    frozen = CACHE / (split + ".json")
    if frozen.exists() and json.loads(frozen.read_bytes()) != manifest:
        raise RuntimeError("Candidate changed. Use a fresh checkpoint directory.")
    if result.exists():
        raise FileExistsError(result)
    if not frozen.exists():
        frozen.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log = CACHE / (split + ".jsonl")
    rows = list(map(json.loads, log.read_bytes().splitlines())) if log.exists() else []
    if [r["index"] for r in rows] != list(range(len(rows))) or len(rows) > len(refs):
        raise RuntimeError("Invalid checkpoint order")
    print(split, "verified", len(refs), "images. Starting from", len(rows), flush=True)
    with log.open("a", encoding="utf-8") as stream:
        for index, (key, jpeg) in enumerate(photos(source, list(refs))):
            if index < len(rows):
                continue
            row = measure_one(client, ROUTE, jpeg, refs[key])
            row.update(index=index, country=key[:3], condition=photo_condition(key.split("/")[1]))
            stream.write(json.dumps(row) + "\n")
            stream.flush()
            rows.append(row)
            if len(rows) % 20 == 0:
                print(split, len(rows), "of", len(refs), flush=True)
    if manifest["reader_digest"] != digest_sources():
        raise RuntimeError("Reader changed during evaluation")
    summary = describe(rows)
    manifest[ROUTE] = summary
    if split == "test":
        old = list(map(json.loads, (WORK / "raw.jsonl").read_bytes().splitlines()))
        if describe(old) != previous[ROUTE]:
            raise RuntimeError("Archived scores changed")
        manifest["paired"] = paired_changes(old, rows)
    with result.open("x", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    print(split, summary["totals"], summary["documents"], summary["median_ms"], flush=True)


def main():
    require_worker()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    with tarfile.open(midv_archive(ROOT, "templates"), "r:") as source, worker_client() as client:
        meta = midv_annotations(source)
        split = midv_split(meta)
        validation = {}
        for key in split["validation"]:
            ref = midv_reference(meta[key])
            validation[key] = score_mrz(ref, ref)["expected"]
        for name, refs, path in [
                ("validation", validation, "results/validation80/fullpage-fastmrz-retry.json"),
                ("test", split_references(meta), "results/holdout298/fullpage-fastmrz.json")]:
            if (OUTPUT / (name + ".json")).exists():
                if json.loads((OUTPUT / (name + ".json")).read_bytes())["reader_digest"] != digest_sources():
                    raise RuntimeError("Reader changed between splits")
                continue
            evaluate(client, source, name, refs, json.loads(Path(path).read_bytes()))


if __name__ == "__main__":
    main()
