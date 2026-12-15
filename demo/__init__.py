"""Serve a rate-limited public demo alongside the authenticated API."""
from asyncio import timeout
from collections import deque
from pathlib import Path
from time import monotonic

from fastapi import Depends, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from starlette.concurrency import run_in_threadpool

from passport_reader.api import Passport, create_app, raw_image, read_passport, reserve_slot, settings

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
DEMO_PER_MINUTE = 12
app.state.demo_reads = deque()


@app.get("/", include_in_schema=False)
def index():
    html = (HERE / "index.html").read_text(encoding="utf-8")
    html = html.replace("{{bytes}}", str(settings.max_bytes)).replace("{{pixels}}", str(settings.max_pixels))
    return HTMLResponse(html, headers=HEADERS)


@app.get("/demo/{name}", include_in_schema=False)
def asset(name: str):
    if name not in ASSETS:
        raise HTTPException(404)
    return FileResponse(ASSETS[name], headers=HEADERS)


@app.post("/demo/read", dependencies=[Depends(reserve_slot)], response_model=Passport, include_in_schema=False)
async def demo_read(request: Request):
    # This is public. The custom header prevents cross-origin browser submissions,
    # but is not a credential. The single worker shares a bounded, anonymous budget.
    if request.headers.get("x-passport-demo") != "1" or request.headers.get("sec-fetch-site") not in (None, "same-origin"):
        raise HTTPException(403, "Use the demo page.")
    reads = request.app.state.demo_reads
    now = monotonic()
    while reads and now - reads[0] >= 60:
        reads.popleft()
    if len(reads) >= DEMO_PER_MINUTE:
        retry = max(1, 60 - int(now - reads[0]))
        raise HTTPException(429, "Demo busy.", headers={"Retry-After": str(retry)})
    reads.append(now)
    try:
        async with timeout(30):
            data, media_type = await raw_image(request, phone_picker=True)
    except TimeoutError as exc:
        raise HTTPException(408, "Upload timed out.") from exc
    return await run_in_threadpool(read_passport, data, media_type, date_format="tr")
