"""Validate raw transcripts and report paired outcomes without exporting passport values."""
import csv
import hashlib
import json
from pathlib import Path
import tarfile
import numpy as np

from benchmarks.validation80 import OUT, ROOT, FAST, MEDIUM
from benchmarks.hf_mrz import MODELS as HF_MODELS
from benchmarks.midv_data import midv_annotations, midv_reference, midv_split, photo_condition
from benchmarks.midv_scoring import MRZ_FIELDS, score_mrz
from scripts.study8_report import disputed, fusion, estimate

RESULTS = Path("results/validation80")
COMBINED = "Medium + FastMRZ"
MODELS = (FAST, MEDIUM, COMBINED)
VIEWS = ("template", "photo")


def load_rows(view, name, keys, meta):
    data = json.loads((OUT / f"{view}-{name}.json").read_bytes())
    rows = data["rows"]
    expected_workers = 1 if name == FAST else {"template": 5, "photo": 4}[view]
    revision = "3.1.1" if name == FAST else HF_MODELS[MEDIUM][1]
    if data["workers"] != expected_workers or data.get("revision", revision) != revision:
        raise ValueError("Unexpected worker count or model revision for the published protocol")
    if data["model"] != name or data["split"] != "validation" or [r["key"] for r in rows] != keys:
        raise ValueError("Missing, duplicated or reordered samples")
    for row in rows:
        key = row["key"]
        ref = midv_reference(meta[key])
        result = score_mrz(ref, row["raw"])
        expected_condition = photo_condition(key.split("/")[1]) if view == "photo" else "clean"
        if (row["view"] != view or row["condition"] != expected_condition
                or row["reference_sha256"] != hashlib.sha256("".join(ref).encode()).hexdigest()
                or None in result["expected"].values()
                or any(row[k] != value for k, value in result.items())):
            raise ValueError(f"Reference or scoring mismatch for {key}")
    return rows


def compare(a, b):
    if any(a[k] != b[k] for k in ("key","view","pixels_sha256","reference_sha256","expected","condition")):
        raise ValueError("Model inputs differ")
    fast, medium = a["actual"], b["actual"]
    conflict = disputed(fast, medium)
    merged = fusion(medium, fast, "review")
    return conflict, (fast, medium, merged)


def status(pred, ref):
    return "B" if pred is None else "D" if pred == ref else "Y"


def metrics(matrix):
    correct, wrong, empty = [int((matrix == x).sum()) for x in "DYB"]
    return dict(n=len(matrix), correct=correct, wrong=wrong, empty=empty,
                complete=int((matrix == "D").all(1).sum()),
                docs_wrong=int((matrix == "Y").any(1).sum()),
                all_empty=int((matrix == "B").all(1).sum()),
                precision=round(100*correct/(correct+wrong),2) if correct+wrong else None,
                coverage=round(100*(correct+wrong)/matrix.size,2))


def resamples():
    rng = np.random.default_rng(20261214)
    index = rng.integers(0,20,(10000,4,20)) + 20*np.arange(4)[None,:,None]
    return index.reshape(-1,80)


def calculate():
    with tarfile.open(ROOT / "templates.tar", "r:") as tar:
        meta = midv_annotations(tar)
    split = midv_split(meta)
    keys = split["validation"]
    if len(keys) != 80 or set(keys).intersection(split["pilot"]+split["test"]):
        raise ValueError("Unexpected split")
    if len(set(midv_reference(meta[k]) for k in keys+split["pilot"])) != 100:
        raise ValueError("Duplicate MRZ in pilot/validation")
    if any(len(set(key.split("/")[0] for key in keys[i:i+20])) != 1 for i in range(0,80,20)):
        raise ValueError("Country block mismatch")
    idx = resamples()
    tables = {k:[] for k in ("summary","contrasts","fields","conditions","documents","fusion_audit")}
    vectors = {}
    for view in VIEWS:
        fast, medium = [load_rows(view,n,keys,meta) for n in MODELS[:2]]
        records = [compare(a,b) for a,b in zip(fast,medium,strict=True)]
        conditions = np.array([r["condition"] for r in fast])
        conflicts = np.array([r[0] for r in records])
        for j,model in enumerate(MODELS):
            info = dict(view=view, model=model)
            matrix = np.array([[status(preds[j][k],r["expected"][k]) for k in MRZ_FIELDS]
                               for (_,preds),r in zip(records,fast,strict=True)])
            counts = (matrix == "D").sum(1)
            vectors[view,model] = counts
            tables["summary"].append(dict(**info, **metrics(matrix), **estimate(counts,idx),
                review=int(conflicts.sum()) if j==2 else None))
            for i,k in enumerate(MRZ_FIELDS):
                tables["fields"].append(dict(**info,field=k,**{s:int((matrix[:,i]==code).sum())
                    for s,code in zip(("correct","wrong","empty"),"DYB")}))
            for cond in sorted(set(conditions)):
                mask = conditions == cond
                tables["conditions"].append(dict(**info,condition=cond,**metrics(matrix[mask]),
                    review=int(conflicts[mask].sum()) if j==2 else None))
            for i,row in enumerate(matrix):
                tables["documents"].append(dict(**info,doc=i+1, country_group=i//20+1, condition=conditions[i],
                    review=int(conflicts[i]) if j==2 else None, **dict(zip(MRZ_FIELDS,row))))
        for source in ("agreement","fast_only","medium_only","both_empty","review"):
            results = []
            for (conflict,(f,m,out)),row in zip(records,fast,strict=True):
                for k in MRZ_FIELDS:
                    category = ("review" if conflict else "agreement" if f[k] and m[k] else
                                "fast_only" if f[k] else "medium_only" if m[k] else "both_empty")
                    if category == source:
                        results.append(status(out[k], row["expected"][k]))
            tables["fusion_audit"].append(dict(view=view,source=source,correct=results.count("D"),
                                               wrong=results.count("Y"),empty=results.count("B")))
        for left,right in [(COMBINED,FAST),(COMBINED,MEDIUM),(MEDIUM,FAST)]:
            diff = vectors[view,left] - vectors[view,right]
            tables["contrasts"].append(dict(view=view,left=left,right=right,better=int((diff>0).sum()),
                equal=int((diff==0).sum()),worse=int((diff<0).sum()),**estimate(diff,idx)))
    return tables


def export(tables):
    RESULTS.mkdir(parents=True,exist_ok=True)
    for name, rows in tables.items():
        with (RESULTS / (name+".csv")).open("w",newline="",encoding="utf8") as f:
            writer = csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    tables = calculate()
    export(tables)
    for row in tables["summary"]:
        print(row)
