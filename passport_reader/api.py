"""In-memory HTTP interface for the TD3 reader and optional offline experiments."""

from contextlib import asynccontextmanager
from io import BytesIO
from secrets import compare_digest
from threading import BoundedSemaphore
from time import perf_counter

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field
from python_multipart.exceptions import MultipartParseError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from .config import FAST_ID, OCR_ID, Settings
from .engine import OcrUnavailable, extract
from .ocr import visual_views
from .registry import AdapterRegistry, ModelUnavailable
from .reliability import DateFormat, withhold_conflicts
from .schema import ExtractionResponse

settings = Settings.from_env()
registry = AdapterRegistry(settings)
MAX_BYTES = settings.max_bytes
MAX_PIXELS = settings.max_pixels
IMAGE_TYPES = {"image/png": "PNG", "image/jpeg": "JPEG"}
FORM_OVERHEAD = 65536
DATE_PATTERN = r"^(?:[0-9]{6}|[0-9]{2}\.[0-9]{2}\.(?:[0-9]{2}|[0-9]{4}))$"


class Passport(BaseModel):
    """Dates default to YYMMDD. With date_format=tr use DD.MM.YYYY or DD.MM.YY if the century is unknown."""
    given_names: str | None
    surname: str | None
    passport_number: str | None
    nationality: str | None
    birth_date: str | None = Field(pattern=DATE_PATTERN)
    sex: str | None
    expiry_date: str | None = Field(pattern=DATE_PATTERN)


routes = APIRouter()


def warm_ocr():
    with Image.new("RGB", (320, 200), "white") as page:
        registry.predict(page, settings.default, perf_counter())


@asynccontextmanager
async def lifespan(application):
    application.state.ready = False
    if settings.default in (OCR_ID, FAST_ID):
        try:
            await run_in_threadpool(warm_ocr)
            application.state.ready = True
        except (OcrUnavailable, ModelUnavailable):
            # Keep liveness available so a failed deployment can be diagnosed.
            pass
    try:
        yield
    finally:
        application.state.ready = False


async def authorize(request: Request):
    if settings.api_key:
        supplied = request.headers.getlist("authorization")
        expected = b"Bearer " + settings.api_key.encode("ascii")
        if len(supplied) != 1 or not compare_digest(supplied[0].encode("latin1"), expected):
            raise HTTPException(401, "Invalid credentials.", headers={"WWW-Authenticate": "Bearer"})


async def reserve_slot(request: Request):
    state = request.app.state
    if settings.production and not state.ready:
        raise HTTPException(503, "OCR is unavailable.")
    if not state.slots.acquire(blocking=False):
        raise HTTPException(503, "Service busy.", headers={"Retry-After": "2"})
    try:
        yield
    finally:
        state.slots.release()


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
    declared = (value or "").partition(";")[0].strip().lower()
    return "image/jpeg" if declared in {"image/jpg", "image/pjpeg"} else declared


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


@routes.get("/health")
def health():
    return {"status": "ok", "default_model": settings.default}


@routes.get("/ready")
async def ready(request: Request):
    if not request.app.state.ready:
        raise HTTPException(503, "OCR is unavailable.")
    return {"status": "ready"}


@routes.get("/models", dependencies=[Depends(authorize)])
def models():
    return {"default": settings.default, "models": registry.catalog()}


def run_extraction(data: bytes, media_type: str, model_id: str):
    start = perf_counter()
    with decode_image(data, media_type) as image:
        try:
            return registry.predict(image, model_id, start)
        except (OcrUnavailable, ModelUnavailable) as exc:
            raise HTTPException(503, "Selected model is unavailable. Check local setup.") from exc


@routes.post("/extract", dependencies=[Depends(authorize), Depends(reserve_slot)], response_model=ExtractionResponse,
          summary="Extract passport fields",
          openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {
              "schema": {"type": "object", "required": ["file"],
                         "properties": {"file": {"type": "string", "format": "binary"}}}}}}},
          responses={413: {"description": "Byte or pixel limit exceeded"},
                     415: {"description": "Unsupported media"}, 422: {"description": "Invalid input"},
                     503: {"description": "Model unavailable"}})
async def extract_upload(request: Request, model: str | None = None):
    model_id = settings.default if model is None else model
    if model_id not in settings.enabled:
        raise HTTPException(422, "Unknown or disabled model configuration.")
    data, media_type = await uploaded_image(request)
    return await run_in_threadpool(run_extraction, data, media_type, model_id)


def read_passport(data: bytearray, media_type: str, *, date_format: DateFormat = "mrz"):
    with decode_image(data, media_type) as image:
        try:
            if settings.default == FAST_ID:
                return registry.predict(image, FAST_ID, perf_counter(), seven_fields=True, date_format=date_format)
            fields = extract(image)
            if not any(fields.values()):
                return fields
            visual, confirmation = visual_views(image.convert("L"))
            return withhold_conflicts(fields, visual, confirmation, date_format=date_format)
        except (OcrUnavailable, ModelUnavailable) as exc:
            raise HTTPException(503, "OCR is unavailable. Check local setup.") from exc


async def raw_image(request: Request, *, phone_picker=False):
    media_type = mime(request.headers.get("content-type"))
    # Some pickers transcode HEIF to JPEG while retaining the old or a generic MIME.
    sniff = phone_picker and media_type in {"", "application/octet-stream", "image/heic", "image/heif"}
    if not sniff and media_type not in IMAGE_TYPES:
        raise HTTPException(415, "Use image/jpeg or image/png.")
    data = bytearray()
    async for chunk in bounded_chunks(request, MAX_BYTES):
        data.extend(chunk)
    if sniff:
        if data.startswith(b"\xff\xd8\xff"):
            media_type = "image/jpeg"
        elif data.startswith(b"\x89PNG\r\n\x1a\n"):
            media_type = "image/png"
        else:
            raise HTTPException(415, "Use image/jpeg or image/png.")
    return data, media_type


@routes.post("/v1/passports/extract", dependencies=[Depends(authorize), Depends(reserve_slot)], response_model=Passport,
          summary="Original raw-image contract",
          openapi_extra={"requestBody": {"required": True, "content": {
              mime: {"schema": {"type": "string", "format": "binary"}} for mime in IMAGE_TYPES}}})
async def extract_passport(request: Request, date_format: DateFormat = "mrz"):
    data, media_type = await raw_image(request)
    return await run_in_threadpool(read_passport, data, media_type, date_format=date_format)


def create_app():
    application = FastAPI(title="Passport Intelligence API", version="2.0.0", lifespan=lifespan,
                          openapi_url=None if settings.production else "/openapi.json",
                          description="Extract visible passport fields with evidence and TD3 checks.")
    application.state.ready = False
    application.state.slots = BoundedSemaphore(settings.max_inflight)

    @application.middleware("http")
    async def prevent_caching(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    application.include_router(routes)
    return application


app = create_app()
