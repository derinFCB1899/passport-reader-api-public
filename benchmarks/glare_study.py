"""Replay the 298 images and separately inspect the 17 previously empty glare cases."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import tarfile

from .fullpage_worker import (ROUTES, digest_references, digest_sources, fingerprint,
                              require_worker, worker_client)
from .fullpage_holdout import describe, photos, split_references
from .fullpage_validation import measure_one
from .geometry_comparison import paired_changes
from .midv_data import midv_annotations, midv_archive
from .validation80 import ROOT

OUT = Path("results/glare")
WORK = ROOT / "glare"
RAW, MULTI = ROUTES


def empty_glare(rows):
    return [x["index"] for x in rows if x["condition"] == "glare" and x["status"] == 200
            and set(x["codes"].values()) == {"empty"}]


def quality_only(client, jpeg):
    response = client.post(MULTI, files={"file": ("page.jpg", jpeg, "image/jpeg")})
    response.raise_for_status()
    result = response.json()
    quality = result["validation"].get("quality") or {}
    return dict(readability=quality.get("mrz_readability", "unknown"),
                suspected=quality.get("glare_suspected"),
                retake=quality.get("retake_recommended", False),
                raw_mrz_exposed=result["data"]["mrz"] is not None)


def main():
    require_worker()
    previous = json.loads(Path("results/geometry/test.json").read_bytes())
    baseline = list(map(json.loads, (ROOT / "geometry/test.jsonl").read_bytes().splitlines()))
    indices = empty_glare(baseline)
    if len(indices) != 17 or describe(baseline) != previous[RAW]:
        raise ValueError("Baseline differs from the published run")
    WORK.mkdir(exist_ok=True, parents=True)
    OUT.mkdir(exist_ok=True, parents=True)
    dest = OUT / "comparison.json"
    if dest.exists():
        raise FileExistsError(dest)
    with tarfile.open(midv_archive(ROOT, "templates"), "r:") as source, worker_client(timeout=120) as client:
        refs = split_references(midv_annotations(source))
        keys = list(refs)
        digest = hashlib.sha256()
        for _, jpeg in photos(source, keys):
            digest.update(hashlib.sha256(jpeg).digest())
        config = dict(jpeg_digest=digest.hexdigest(), reference_digest=digest_references(refs),
                      **fingerprint())
        if any(previous[k] != v for k, v in config.items() if k != "reader_digest"):
            raise ValueError("Inputs, OCR or settings differ from the baseline")
        config["baseline_reader_digest"] = previous["reader_digest"]
        manifest = WORK / "manifest.json"
        if manifest.exists() and json.loads(manifest.read_bytes()) != config:
            raise RuntimeError("Checkpoint is for another experiment")
        manifest.write_text(json.dumps(config, indent=2), encoding="utf-8")
        log = WORK / "raw.jsonl"
        rows = list(map(json.loads, log.read_bytes().splitlines())) if log.exists() else []
        if [r["index"] for r in rows] != list(range(len(rows))) or len(rows) > len(keys):
            raise ValueError("Incomplete checkpoint")
        with log.open("a", encoding="utf-8") as stream:
            for i, (key, jpeg) in enumerate(photos(source, keys)):
                if i < len(rows):
                    continue
                result = measure_one(client, RAW, jpeg, refs[key])
                result.update(index=i, country=baseline[i]["country"], condition=baseline[i]["condition"])
                rows.append(result)
                stream.write(json.dumps(result) + "\n")
                stream.flush()
                if (i + 1) % 25 == 0 or i + 1 == len(keys):
                    print(RAW, i + 1, "of", len(keys), flush=True)
        focus = [rows[i] for i in indices]
        print("Previously blank:", describe(focus)["totals"], flush=True)
        checks = [quality_only(client, image) for _, image in photos(source, [keys[i] for i in indices])]
        if config["reader_digest"] != digest_sources():
            raise RuntimeError("Source changed while testing")
        config.update(n=len(rows), focus=describe(focus), paired=paired_changes(baseline, rows),
                      quality=dict(readability=Counter(x["readability"] for x in checks),
                                   glare=Counter(str(x["suspected"]) for x in checks),
                                   retake=sum(x["retake"] for x in checks),
                                   raw_mrz_exposed=sum(x["raw_mrz_exposed"] for x in checks)))
        config[RAW] = describe(rows)
        with dest.open("x", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
            f.write("\n")
        print(config[RAW]["totals"], config["paired"], config["quality"])


if __name__ == "__main__":
    main()
