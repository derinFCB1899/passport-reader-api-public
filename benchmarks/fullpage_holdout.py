"""Single frozen evaluation of MIDV test photos. Only aggregate scores are published."""
import hashlib
import json
import platform
import tarfile
from collections import defaultdict
from pathlib import Path
from statistics import mean

from .fullpage_worker import ROUTES, digest_references, digest_sources, fingerprint, worker_client
from .fullpage_validation import measure_one, summarize
from .midv_data import (midv_annotations, midv_archive, midv_photo_subset, midv_reference,
                        midv_split, photo_condition)
from .midv_scoring import score_mrz
from .validation80 import ROOT

OUT = Path("results/holdout298/fullpage-fastmrz.json")
WORK = ROOT / "frozen298"


def split_references(meta):
    split = midv_split(meta)
    keys = split["pilot"] + split["validation"] + split["test"]
    if ([len(split[k]) for k in ("pilot", "validation", "test")] != [20, 80, 298]
            or len(set(keys)) != 398 or len({midv_reference(meta[k]) for k in keys}) != 398):
        raise ValueError("Split sizes or reference uniqueness changed")
    refs = {}
    for key in split["test"]:
        ref = midv_reference(meta[key])
        refs[key] = score_mrz(ref, ref)["expected"]
        if None in refs[key].values():
            raise ValueError("Incomplete test labels")
    return refs


def photos(source, keys):
    """Read a bounded batch at a time. Check TAR member names and lengths on each pass."""
    for start in range(0, len(keys), 12):
        batch = keys[start:start + 12]
        _, files = midv_photo_subset(ROOT, source, batch)
        for key in batch:
            yield key, files[key]


def describe(rows):
    outcome = summarize(rows)
    outcome.update(n=len(rows), mean_ms=round(mean(r["elapsed_ms"] for r in rows), 2),
                   total_ms=round(sum(r["elapsed_ms"] for r in rows), 2))
    for group in ("country", "condition"):
        groups = defaultdict(list)
        for row in rows:
            groups[row[group]].append(row)
        outcome[group] = {}
        for name, items in groups.items():
            stats = summarize(items)
            stats.pop("fields")
            outcome[group][name] = dict(n=len(items), **stats)
    return outcome


def run_route(client, route, source, refs):
    # A stopped process can resume at the next JPEG without rescoring completed requests.
    log = WORK / ("raw.jsonl" if route == ROUTES[0] else "multipart.jsonl")
    rows = [json.loads(line) for line in log.read_bytes().splitlines()] if log.exists() else []
    if len(rows) > len(refs):
        raise ValueError("Checkpoint larger than test split")
    with log.open("a", encoding="utf-8") as stream:
        for i, (key, jpeg) in enumerate(photos(source, list(refs))):
            if i < len(rows):
                if rows[i]["index"] != i:
                    raise ValueError("Checkpoint order changed")
                continue
            row = measure_one(client, route, jpeg, refs[key])
            row.update(index=i, country=key[:3], condition=photo_condition(key.split("/")[1]))
            stream.write(json.dumps(row) + "\n")
            stream.flush()
            rows.append(row)
            if len(rows) % 25 == 0 or len(rows) == len(refs):
                print(route, len(rows), "of", len(refs), flush=True)
    return describe(rows)


def main():
    if OUT.exists():
        raise SystemExit("The final result already exists. Refusing to repeat the holdout.")
    environment = fingerprint()
    if environment["limits"] != {"bytes": 10485760, "pixels": 16000000}:
        raise SystemExit("Upload limits differ from the validation run")
    WORK.mkdir(exist_ok=True, parents=True)
    with tarfile.open(midv_archive(ROOT, "templates"), "r:") as source:
        refs = split_references(midv_annotations(source))
        digest = hashlib.sha256()
        hashes = set()
        for _, jpeg in photos(source, list(refs)):
            value = hashlib.sha256(jpeg).digest()
            hashes.add(value)
            digest.update(value)
        if len(hashes) != len(refs):
            raise ValueError("Duplicate test photos")
        split = midv_split(midv_annotations(source))
        if any(hashlib.sha256(jpeg).digest() in hashes
               for _, jpeg in photos(source, split["pilot"] + split["validation"])):
            raise ValueError("Photo overlap with earlier development data")
        report = dict(dataset="MIDV-2020 Zenodo 18786808 test photos", n=len(refs),
                      jpeg_digest=digest.hexdigest(), reference_digest=digest_references(refs),
                      python=platform.python_version(), cpu=platform.processor(), os=platform.system(),
                      transport="loopback", **environment)
        manifest = WORK / "manifest.json"
        if manifest.exists():
            if json.loads(manifest.read_bytes()) != report:
                raise RuntimeError("Frozen inputs, engine or environment changed")
        else:
            manifest.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("Verified all 298 test photos and checked for overlap", flush=True)
        with worker_client() as client:
            for route in ROUTES:
                report[route] = run_route(client, route, source, refs)
        if digest_sources() != report["reader_digest"]:
            raise RuntimeError("Reader changed during evaluation")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with OUT.open("x", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
            f.write("\n")
        for route in ROUTES:
            print(route, report[route]["http"], report[route]["totals"], report[route]["median_ms"])


if __name__ == "__main__":
    main()
