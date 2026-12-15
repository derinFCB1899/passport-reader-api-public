"""Shared safeguards for the protected, local full-page studies."""
from contextlib import contextmanager
import hashlib
from importlib.metadata import version
import json
from pathlib import Path

import httpx

from passport_reader.api import settings
from passport_reader.config import FAST_ID
from passport_reader.ocr import TesseractAdapter

ROUTES = ("/v1/passports/extract", "/extract")
PACKAGES = ("fastapi", "pillow", "httpx", "starlette", "fastmrz", "opencv-python-headless", "numpy")


def digest_sources():
    """Ignore platform-specific line endings when comparing reader revisions."""
    digest = hashlib.sha256()
    for path in sorted(Path("passport_reader").glob("*.py")):
        digest.update(path.name.encode())
        digest.update(hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).digest())
    return digest.hexdigest()


def digest_references(refs):
    return hashlib.sha256(json.dumps(refs, sort_keys=True).encode()).hexdigest()


def require_worker():
    if not settings.production or settings.enabled != (FAST_ID,) or settings.max_inflight != 1:
        raise RuntimeError("Use one protected FastMRZ worker with one in-flight request")


def fingerprint():
    """Record execution settings without serializing the API key."""
    require_worker()
    from passport_reader.fast_td3 import WEIGHT_SHA

    return dict(model_id=FAST_ID, reader_digest=digest_sources(), weights_sha256=WEIGHT_SHA,
                tesseract=TesseractAdapter().info.revision,
                limits=dict(bytes=settings.max_bytes, pixels=settings.max_pixels),
                packages={name: version(name) for name in PACKAGES})


@contextmanager
def worker_client(timeout=90):
    require_worker()
    headers = {"Authorization": "Bearer " + settings.api_key}
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=timeout, headers=headers,
                      trust_env=False, follow_redirects=False) as client:
        if client.get("/ready").status_code != 200:
            raise RuntimeError("Local OCR worker is not ready")
        catalog = client.get("/models")
        if catalog.status_code != 200 or catalog.json().get("default") != FAST_ID:
            raise RuntimeError("Expected the protected FastMRZ worker")
        yield client
