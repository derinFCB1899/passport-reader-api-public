"""Serve the upload screen alongside the unchanged OCR endpoints."""
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse, HTMLResponse

from passport_reader.api import create_app, settings

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ASSETS = {
    "screen.css": HERE / "screen.css",
    "screen.js": HERE / "screen.js",
    "passport.svg": HERE / "passport.svg",
    "clean.png": ROOT / "evaluation/holdout/samples/fin.png",
    "masked.png": ROOT / "evaluation/samples/kaya-names-hidden.png",
    "conflict.png": ROOT / "datasets/samples/test-b-conflict.png",
}
HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob:; "
        "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    ),
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-Robots-Tag": "noindex, nofollow",
}
app = create_app()


@app.get("/", include_in_schema=False)
def index():
    html = (HERE / "index.html").read_text(encoding="utf-8")
    html = html.replace("{{auth}}", "yes" if settings.api_key else "no")
    html = html.replace("{{bytes}}", str(settings.max_bytes)).replace("{{pixels}}", str(settings.max_pixels))
    return HTMLResponse(html, headers=HEADERS)


@app.get("/demo/{name}", include_in_schema=False)
def asset(name: str):
    if name not in ASSETS:
        raise HTTPException(404)
    return FileResponse(ASSETS[name], headers=HEADERS)
