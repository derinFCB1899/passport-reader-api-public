"""Score original MIDV validation JPEGs in process or through a local HTTP worker."""
import hashlib
import json
import platform
import tarfile
from pathlib import Path
from collections import Counter
from importlib.metadata import version
from statistics import median
from time import perf_counter

from fastapi.testclient import TestClient
from PIL import Image
from io import BytesIO

from passport_reader import engine, ocr
from passport_reader.api import app, decode_image, settings, registry
from passport_reader.config import OCR_ID, FAST_ID
from passport_reader.ocr import TesseractAdapter
from .midv_data import midv_annotations, midv_archive, midv_photo_subset, midv_reference, midv_split
from .midv_scoring import MRZ_FIELDS, score_mrz
from .validation80 import ROOT


def common_fields(payload):
    """Project ISO dates to the six digits visible in the MRZ. Never infer centuries."""
    data = payload["data"]
    dates = {"birth_date": "date_of_birth", "expiry_date": "date_of_expiry"}
    result = {}
    for key in MRZ_FIELDS:
        value = data[dates.get(key, key)]
        result[key] = value.replace("-", "")[2:] if key in dates and value else value
    return result


def measure_one(client, route, jpeg, expected):
    """Keep only status, client-side elapsed time and exact-match outcomes."""
    args = (dict(files={"file": ("page.jpg", jpeg, "image/jpeg")})
            if route == "/extract" else
            dict(content=jpeg, headers={"Content-Type": "image/jpeg"}))
    if route == "/demo/read":
        args["headers"]["X-Passport-Demo"] = "1"
    start = perf_counter()
    response = client.post(route, **args)
    elapsed = (perf_counter() - start) * 1000
    codes = {}
    if response.status_code == 200:
        actual = common_fields(response.json()) if route == "/extract" else response.json()
        if route == "/demo/read":
            for field in ("birth_date", "expiry_date"):
                if actual[field]:
                    day, month, year = actual[field].split(".")
                    actual[field] = year[-2:] + month + day
        codes = {k: "empty" if actual[k] is None else "correct" if actual[k] == expected[k]
                 else "wrong" for k in MRZ_FIELDS}
    return dict(status=response.status_code, elapsed_ms=elapsed, codes=codes)


def summarize(rows):
    fields = {k: Counter(correct=0, wrong=0, empty=0) for k in MRZ_FIELDS}
    docs = Counter(complete=0, all_empty=0, any_wrong=0)
    statuses, durations = Counter(), []
    for row in rows:
        durations.append(row["elapsed_ms"])
        statuses[str(row["status"])] += 1
        if row["status"] != 200:
            continue
        codes = row["codes"]
        for k, code in codes.items():
            fields[k][code] += 1
        docs["complete"] += set(codes.values()) == {"correct"}
        docs["all_empty"] += set(codes.values()) == {"empty"}
        docs["any_wrong"] += "wrong" in codes.values()
    totals = {s: sum(row[s] for row in fields.values()) for s in ("correct", "wrong", "empty")}
    return dict(http=statuses, documents=docs, totals=totals, fields=fields,
                median_ms=round(median(durations), 2),
                p95_ms=round(sorted(durations)[(95 * len(durations) - 1) // 100], 2))


def measure(client, route, files, references):
    rows = []
    for i, (key, expected) in enumerate(references.items(), 1):
        rows.append(measure_one(client, route, files[key], expected))
        if i % 20 == 0:
            print(route, i, flush=True)
    return summarize(rows)


def grid_diagnostic(files):
    """Count pre-OCR row candidates. Do not send any crops or reference boxes to OCR."""
    counts = Counter()
    for jpeg in files.values():
        with Image.open(BytesIO(jpeg)) as source:
            if len(jpeg) > settings.max_bytes:
                counts["over_bytes"] += 1
                continue
            if source.width * source.height > settings.max_pixels:
                counts["over_pixels"] += 1
                continue
        with decode_image(jpeg, "image/jpeg") as page, page.convert("L") as gray:
            first, second = ocr._mrz_views(None, gray, None,
                                           grid=lambda _, view, mask, data: len(engine._rows(mask)))
            counts[f"rows_{first}_{second}"] += 1
    return dict(counts)


def run(grid_only=False, loopback=False, demo_only=False):
    if demo_only and (loopback or grid_only or settings.default != FAST_ID):
        raise ValueError("Demo benchmark requires local FastMRZ TestClient mode")
    if settings.default not in (OCR_ID, FAST_ID) or (grid_only and settings.default != OCR_ID):
        raise ValueError("Use Tesseract for grid diagnostics or select a supported OCR model")
    with tarfile.open(midv_archive(ROOT, "templates"), "r:") as tar:
        meta = midv_annotations(tar)
        split = midv_split(meta)
        keys = split["validation"]
        if len(set(keys)) != 80 or set(keys).intersection(split["pilot"] + split["test"]):
            raise ValueError("Validation split changed")
        references = {}
        for key in keys:
            ref = midv_reference(meta[key])
            references[key] = score_mrz(ref, ref)["expected"]
            if None in references[key].values():
                raise ValueError("Incomplete reference")
        _, files = midv_photo_subset(ROOT, tar, keys)
    digest = hashlib.sha256()
    for key in keys:
        digest.update(hashlib.sha256(files[key]).digest())
    report = dict(dataset="MIDV-2020 Zenodo 18786808 validation photos", n=len(keys),
                  jpeg_digest=digest.hexdigest(), model_id=settings.default,
                  python=platform.python_version(), os=platform.system(), cpu=platform.processor(),
                  packages={k: version(k) for k in ("fastapi", "pillow", "httpx", "starlette")},
                  limits=dict(bytes=settings.max_bytes, pixels=settings.max_pixels))
    if grid_only:
        report["model"] = TesseractAdapter().info.revision
        report["grid"] = grid_diagnostic(files)
        print(json.dumps(report, indent=2))
        return report
    headers = {"Authorization": "Bearer " + settings.api_key} if settings.api_key else {}
    if demo_only:
        import demo
        from unittest.mock import patch
        session = TestClient(demo.app, headers={"Sec-Fetch-Site": "same-origin"})
        with patch.object(demo, "DEMO_PER_MINUTE", len(keys)), session as client:
            if client.get("/ready").status_code != 200:
                raise RuntimeError("Demo startup failed")
            report.update(transport="local demo TestClient", model=registry.runtime()["revision"],
                          demo_budget=len(keys), date_scoring="Compare YYMMDD only")
            report["packages"].update({k: version(k) for k in ("fastmrz", "opencv-python-headless", "numpy")})
            report["/demo/read"] = measure(client, "/demo/read", files, references)
            print(json.dumps(report, indent=2))
            return report
    if loopback:
        import httpx
        session = httpx.Client(base_url="http://127.0.0.1:8000", headers=headers, trust_env=False, timeout=90)
    else:
        session = TestClient(app, headers=headers)
    with session as client:
        if client.get("/ready").status_code != 200:
            raise RuntimeError("OCR startup failed")
        if client.get("/models").json()["default"] != settings.default:
            raise RuntimeError("Wrong server model")
        report["transport"] = "loopback" if loopback else "testclient"
        if not loopback:
            report["model"] = registry.runtime()["revision"]
        if settings.default == FAST_ID:
            report["packages"].update({k: version(k) for k in ("fastmrz", "opencv-python-headless", "numpy")})
        for route in ("/v1/passports/extract", "/extract"):
            report[route] = measure(client, route, files, references)
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grid-only", action="store_true", help="Diagnose localization before recognition")
    parser.add_argument("--demo-only", action="store_true", help="Local anonymous demo route with 80 test slots")
    parser.add_argument("--loopback", action="store_true", help="Use a local worker with matching settings")
    parser.add_argument("--output", type=Path, help="New JSON file for aggregate results")
    args = parser.parse_args()
    if args.output and args.output.exists():
        parser.error("Choose a new output file")
    result = run(args.grid_only, args.loopback, args.demo_only)
    if args.output:
        with args.output.open("x", encoding="utf8") as f:
            json.dump(result, f, indent=2)
            f.write("\n")
    routes = ("/demo/read",) if args.demo_only else ("/v1/passports/extract", "/extract")
    if not args.grid_only and any(result[r]["http"] != {"200": result["n"]} for r in routes):
        raise SystemExit("Incomplete HTTP run. See status counts above.")
