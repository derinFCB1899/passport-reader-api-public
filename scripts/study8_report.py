"""Paired, document-clustered descriptive estimates on private MIDV-2020 pilot runs."""
from collections import Counter
import csv
import hashlib
import json
import re
from pathlib import Path
from statistics import median
import numpy as np

from benchmarks.fullpage import field_scores, INSTRUCTION, LIMIT, read_json
from benchmarks.midv_scoring import MRZ_FIELDS, parse_observation
from benchmarks.page_gguf import WEIGHTS
from benchmarks.study8 import DATA, JOBS, PAGE

RESULTS = Path("results/study8")
OLD = {"paired": ("Tesseract", "EasyOCR", "PP-OCRv4", "Qwen3-VL-2B"),
       "hf-pilot": ("FastMRZ-3.1.1", "PP-OCRv6-medium", "OcrDoc-run6")}
VIEWS = ("template", "photo")
SEED = 20261214


def normalize(path, name, task):
    run = json.loads(path.read_bytes())
    rows = run["rows"]
    if task == "page":
        config = run["config"]
        if name in PAGE:
            repo, sha, files = JOBS[name]
            weights = [repo, sha, *files]
        else:
            weights = list(WEIGHTS[name])
        if config.get("version") != [*weights, "llama.cpp b13267", "Vulkan1"]:
            raise ValueError("Unexpected page model, revision, runtime or device for the frozen pilot")
        if (config["name"], config["prompt"], config["limit"]) != (name, INSTRUCTION, LIMIT):
            raise ValueError("Page protocol mismatch")
        rows = [dict(case, seconds=r["seconds"], scores=field_scores(r["raw"], case["expected"]))
                for case, r in zip(config["inputs"], rows, strict=True)]
    else:
        if (run["model"], run["split"]) != (name, "pilot"):
            raise ValueError("MRZ protocol mismatch")
        for r in rows:
            actual, valid = parse_observation(r["raw"])
            if r["actual"] != actual or r["valid"] != valid:
                raise ValueError("Recorded MRZ differs from current parser")
            r["scores"] = {k: "empty" if r["actual"][k] is None else
                            "correct" if r["actual"][k] == r["expected"][k] else "wrong"
                            for k in MRZ_FIELDS}
            r["bad_length"] = any(len("".join(line.split())) != 44 for line in r["raw"])
    keyed = {(r["key"], r["view"]): r for r in rows}
    if len(keyed) != 40 or len(rows) != 40:
        raise ValueError(f"Missing or duplicate image in {path}")
    return keyed


def verify(runs):
    source, hashes = None, {}
    for (task, name), rows in runs.items():
        refs = {k: (r["expected"], r["condition"]) for k, r in rows.items()}
        if any(set(e) != set(MRZ_FIELDS) or None in e.values() for e, _ in refs.values()):
            raise ValueError("Incomplete reference")
        if source is not None and source != refs:
            raise ValueError(f"Document or reference mismatch in {name}")
        source = refs
        hashes_now = {k: (r["pixels_sha256"], r["reference_sha256"]) if task == "mrz"
                      else r["pixels"] for k, r in rows.items()}
        if hashes.setdefault(task, hashes_now) != hashes_now:
            raise ValueError(f"Pixel or reference digest mismatch in {name}")
    keys = sorted({k for k, _ in source})
    if (set(source) != {(k, v) for k in keys for v in VIEWS} or len(keys) != 20
            or any(source[k, VIEWS[0]][0] != source[k, VIEWS[1]][0] for k in keys)
            or sorted(Counter(k.split("/")[0] for k in keys).values()) != [5]*4):
        raise ValueError("Unpaired views or unbalanced country strata")
    return keys


def load(partial=False):
    files = {("mrz", n): DATA / d / f"pilot-{n}.json"
             for d, names in {**OLD, "study8": JOBS}.items() for n in names}
    files.update({("page", n): DATA / d / f"{n}.json"
                  for d, names in [("fullpage-gguf", ("GLM","Nuqta","Xiaomi")), ("study8", PAGE)]
                  for n in names})
    return {(task, n): normalize(p, n, task) for (task, n), p in files.items()
            if not partial or p.exists()}


def doc_counts(rows):
    return np.asarray([sum(x == "correct" for x in r["scores"].values()) for r in rows])


def bootstrap():
    # Keys are sorted by country. Reuse every index draw across views and models.
    rng = np.random.default_rng(SEED)
    return (rng.integers(0, 5, (10000, 4, 5)) + np.arange(4)[None, :, None]*5).reshape(-1,20)


def estimate(values, index):
    p = 100 * np.asarray(values) / 7
    lo, hi = np.quantile(p[index].mean(axis=1), [.025, .975])
    return dict(pct=round(float(p.mean()), 2), lo=round(float(lo), 2), hi=round(float(hi), 2))


def counts(rows, fields=MRZ_FIELDS):
    tally = Counter(r["scores"][k] for r in rows for k in fields)
    return {k: tally[k] for k in ("correct", "wrong", "empty", "invalid")}


def disputed(a, b):
    return any(v and b[k] and v != b[k] for k, v in a.items())


def fusion(a, b, policy):
    """Exploratory rules see the two observations only, never the label."""
    if policy == "agree":
        return {k: v if v == b[k] else None for k, v in a.items()}
    if policy != "review":
        raise ValueError(policy)
    # One disagreement between nonempty values sends the entire document to review.
    if disputed(a, b):
        return dict.fromkeys(a)
    return {k: v or b[k] for k, v in a.items()}


def exploratory(runs, keys, index):
    table = []
    for v in VIEWS:
        for policy in ("agree", "review"):
            records = []
            for key in keys:
                a, b = [runs["mrz", n][key, v] for n in ("PP-OCRv6-medium", "FastMRZ-3.1.1")]
                output = fusion(a["actual"], b["actual"], policy)
                scores = {k: "empty" if value is None else
                          "correct" if value == a["expected"][k] else "wrong"
                          for k, value in output.items()}
                records.append(dict(scores=scores))
            vec = doc_counts(records)
            table.append(dict(view=v, policy=policy, **counts(records), **estimate(vec, index),
                              all7=int((vec == 7).sum()),
                              all_empty=sum(all(v == "empty" for v in r["scores"].values())
                                            for r in records)))
    return table


def document_scores(runs, keys):
    """Preserve pairing and censor the OCR text. D=correct, Y=wrong, B=empty, R=rejected."""
    symbols = {"correct":"D", "wrong":"Y", "empty":"B", "invalid":"R"}
    rows = []
    for (task, model), cases in runs.items():
        for i, key in enumerate(keys, 1):
            for v in VIEWS:
                sample = cases[key, v]
                rows.append(dict(task=task, model=model, view=v, doc=i, stratum=(i-1)//5+1,
                                 condition=sample["condition"], edits=sample.get("edits"),
                                 **{k:symbols[sample["scores"][k]] for k in MRZ_FIELDS}))
    return rows


def date_patterns():
    """Post-hoc diagnostic on errors only. No format rescoring for the primary endpoint."""
    result = []
    for model in ("Nuqta","Xiaomi","GLM",*PAGE):
        folder = DATA / ("study8" if model in PAGE else "fullpage-gguf")
        run = json.loads((folder / (model+".json")).read_bytes())
        for view in VIEWS:
            tally = Counter()
            for item, row in zip(run["config"]["inputs"],run["rows"],strict=True):
                if item["view"] != view:
                    continue
                scores = field_scores(row["raw"],item["expected"])
                for field in ("birth_date","expiry_date"):
                    if scores[field] != "wrong":
                        continue
                    text = read_json(row["raw"])[field].strip()
                    ref = item["expected"][field]
                    digits = text.replace(".","")
                    if (re.fullmatch(r"(?:[0-9]{8}|[0-9]{2}\.[0-9]{2}\.[0-9]{4})",text)
                            and digits[6:]+digits[2:4]+digits[:2] == ref):
                        tally["dmy"] += 1
                    elif re.fullmatch("[0-9]{8}",text) and digits[2:] == ref:
                        tally["ymd"] += 1
                    else:
                        tally["other"] += 1
            result.append(dict(model=model,view=view,wrong_dates=sum(tally.values()),
                               dmy=tally["dmy"],ymd=tally["ymd"],other=tally["other"]))
    return result


def calculate(runs):
    keys = verify(runs)
    index = bootstrap()
    summary, contrasts, fields, conditions, manifest = [], [], [], [], []
    vectors = {}
    for (task, name), samples in runs.items():
        for view in VIEWS:
            rows = [samples[k, view] for k in keys]
            scores = doc_counts(rows)
            vectors[task, name, view] = scores
            info = dict(task=task, model=name, view=view)
            c = counts(rows)
            n_filled = c["correct"] + c["wrong"]
            total = len(rows)*7
            mrz = task == "mrz"
            summary.append(dict(**info, n=len(rows), total=total, **c, **estimate(scores, index),
                all7=int((scores == 7).sum()), docs_with_wrong=sum("wrong" in r["scores"].values() for r in rows),
                precision=round(100*c["correct"]/n_filled, 2) if n_filled else None,
                coverage=round(100*n_filled/total, 2),
                cer=round(100*sum(r["edits"] for r in rows)/(88*len(rows)), 2) if mrz else None,
                exact=sum(r["exact"] for r in rows) if mrz else None,
                valid=sum(r["valid"] for r in rows) if mrz else None,
                bad_length=sum(r["bad_length"] for r in rows) if mrz else None,
                median_ms=round(1000*median(r["seconds"] for r in rows), 2)))
            for k in MRZ_FIELDS:
                fields.append(dict(**info, field=k, **counts(rows, [k])))
            if view == "photo":
                for cond in sorted({r["condition"] for r in rows}):
                    rr = [r for r in rows if r["condition"] == cond]
                    conditions.append(dict(**info, condition=cond, n=len(rr), **counts(rr)))
            digest = hashlib.sha256(json.dumps(
                [(r["key"], r.get("pixels_sha256",r.get("pixels")), r["expected"]) for r in rows],
                ensure_ascii=True, sort_keys=True).encode()).hexdigest()
            manifest.append(dict(**info, sha256=digest))
        diff = vectors[task,name,"photo"] - vectors[task,name,"template"]
        contrasts.append(dict(task=task, left=name, right=name, contrast="photo-template",
                              n_better=int((diff>0).sum()), n_worse=int((diff<0).sum()), **estimate(diff,index)))

    for task, a, b in [("mrz","PP-OCRv6-small","PP-OCRv6-medium"),
                        ("mrz","FastMRZ-3.1.1","PP-OCRv6-medium"), ("page","Nuqta-0.8B","Nuqta")]:
        if (task,a) not in runs or (task,b) not in runs:
            continue
        for v in VIEWS:
            diff = vectors[task,a,v] - vectors[task,b,v]
            contrasts.append(dict(task=task, left=a, right=b, contrast=v,
                n_better=int((diff>0).sum()), n_worse=int((diff<0).sum()), **estimate(diff,index)))
    return {"summary":summary, "contrasts":contrasts, "fields":fields, "exploratory":exploratory(runs,keys,index),
            "documents":document_scores(runs,keys),
            "conditions":conditions, "alignment":manifest}


def export(tables):
    RESULTS.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with (RESULTS / (name+".csv")).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    export(dict(calculate(load()),date_patterns=date_patterns()))
