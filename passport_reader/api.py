"""In-memory HTTP interface for the TD3 reader and optional offline experiments."""

from io import BytesIO
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request, Response
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field
from python_multipart.exceptions import MultipartParseError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from .config import Settings
from .engine import OcrUnavailable, extract
from .ocr import visual_views
from .registry import AdapterRegistry, ModelUnavailable
from .reliability import withhold_conflicts
from .schema import ExtractionResponse

settings = Settings.from_env()
registry = AdapterRegistry(settings)
MAX_BYTES = settings.max_bytes
MAX_PIXELS = settings.max_pixels
IMAGE_TYPES = {"image/png": "PNG", "image/jpeg": "JPEG"}
FORM_OVERHEAD = 65536


class Passport(BaseModel):
    """Original seven-field contract. Dates retain the six printed digits."""
    given_names: str | None
    surname: str | None
    passport_number: str | None
    nationality: str | None
    birth_date: str | None = Field(pattern=r"^[0-9]{6}$")
    sex: str | None
    expiry_date: str | None = Field(pattern=r"^[0-9]{6}$")


app = FastAPI(title="Passport Intelligence API", version="2.0.0",
              description="Extract visible passport fields with evidence and TD3 checks.")


def decode_image(data: bytes | bytearray, media_type: str) -> Image.Image:
    if media_type not in IMAGE_TYPES:
        raise HTTPException(415, "Upload a JPEG or PNG image.")
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG")) as source:
            if source.format != IMAGE_TYPES[media_type]:
                raise HTTPException(415, "Image format differs from the declared media type.")
            if source.width * source.height > MAX_PIXELS:
                raise HTTPException(413, "Image exceeds the pixel limit.")
            if getattr(source, "n_frames", 1) != 1:
                raise HTTPException(422, "Upload a single-frame image.")
            return ImageOps.exif_transpose(source).convert("RGB")
    except Image.DecompressionBombError as exc:
        raise HTTPException(413, "Image exceeds the pixel limit.") from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise HTTPException(422, "Image could not be decoded.") from exc


async def bounded_chunks(request: Request, limit: int):
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > limit:
            raise HTTPException(413, "Upload exceeds the byte limit.")
        yield chunk


def mime(value: str | None):
    return (value or "").partition(";")[0].strip().lower()


async def uploaded_image(request: Request):
    if mime(request.headers.get("content-type")) != "multipart/form-data":
        raise HTTPException(415, "Use multipart/form-data with a file field named file.")
    limit = MAX_BYTES + FORM_OVERHEAD
    parser = MultiPartParser(request.headers, bounded_chunks(request, limit), max_files=1, max_fields=0)
    # The entire envelope is bounded before each write. Even a large accepted file stays in RAM.
    parser.spool_max_size = limit + 1
    try:
        form = await parser.parse()
    except (MultiPartException, MultipartParseError, ValueError) as exc:
        raise HTTPException(422, "Invalid multipart image upload.") from exc
    try:
        part = form.get("file")
        if not isinstance(part, UploadFile):
            raise HTTPException(422, "A file field named file is required.")
        if part.size is None or part.size > MAX_BYTES:
            raise HTTPException(413, "Image exceeds the byte limit.")
        return await part.read(), mime(part.content_type)
    finally:
        await form.close()


@app.get("/health")
def health():
    return {"status": "ok", "default_model": settings.default}


@app.get("/models")
def models():
    return {"default": settings.default, "models": registry.catalog()}


def run_extraction(data: bytes, media_type: str, model_id: str):
    start = perf_counter()
    with decode_image(data, media_type) as image:
        try:
            return registry.predict(image, model_id, start)
        except (OcrUnavailable, ModelUnavailable) as exc:
            raise HTTPException(503, "Selected model is unavailable. Check local setup.") from exc


@app.post("/extract", response_model=ExtractionResponse, summary="Extract passport fields",
          openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {
              "schema": {"type": "object", "required": ["file"],
                         "properties": {"file": {"type": "string", "format": "binary"}}}}}}},
          responses={413: {"description": "Byte or pixel limit exceeded"},
                     415: {"description": "Unsupported media"}, 422: {"description": "Invalid input"},
                     503: {"description": "Model unavailable"}})
async def extract_upload(request: Request, response: Response, model: str | None = None):
    model_id = settings.default if model is None else model
    if model_id not in settings.enabled:
        raise HTTPException(422, "Unknown or disabled model configuration.")
    data, media_type = await uploaded_image(request)
    response.headers["Cache-Control"] = "no-store"
    return await run_in_threadpool(run_extraction, data, media_type, model_id)


def read_passport(data: bytearray, media_type: str):
    with decode_image(data, media_type) as image:
        try:
            fields = extract(image)
            if not any(fields.values()):
                return fields
            visual, confirmation = visual_views(image.convert("L"))
            return withhold_conflicts(fields, visual, confirmation)
        except OcrUnavailable as exc:
            raise HTTPException(503, "OCR is unavailable. Check local setup.") from exc


@app.post("/v1/passports/extract", response_model=Passport, summary="Original raw-image contract",
          openapi_extra={"requestBody": {"required": True, "content": {
              mime: {"schema": {"type": "string", "format": "binary"}} for mime in IMAGE_TYPES}}})
async def extract_passport(request: Request, response: Response):
    media_type = mime(request.headers.get("content-type"))
    if media_type not in IMAGE_TYPES:
        raise HTTPException(415, "Use image/jpeg or image/png.")
    data = bytearray()
    async for chunk in bounded_chunks(request, MAX_BYTES):
        data.extend(chunk)
    response.headers["Cache-Control"] = "no-store"
    return await run_in_threadpool(read_passport, data, media_type)
