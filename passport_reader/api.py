"""HTTP interface for extraction from an upright passport data page."""

from io import BytesIO

from fastapi import FastAPI, HTTPException, Request
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .engine import OcrUnavailable, extract

MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 16_000_000
IMAGE_TYPES = {"image/png": "PNG", "image/jpeg": "JPEG"}


class Passport(BaseModel):
    given_names: str | None = Field(description="MRZ'de görünen adlar")
    surname: str | None = Field(description="MRZ'de görünen soyadı")
    passport_number: str | None
    nationality: str | None = Field(description="MRZ uyruk kodu")
    birth_date: str | None = Field(description="YYMMDD", pattern=r"^[0-9]{6}$")
    sex: str | None
    expiry_date: str | None = Field(description="YYMMDD", pattern=r"^[0-9]{6}$")


app = FastAPI(
    title="Pasaport okuma API’si",
    version="1.0.0",
    description="TD3 pasaport görselinden yedi alan okur. Belirsiz değerleri null döndürür.",
)


def read_passport(data: bytearray, expected_format: str) -> dict[str, str | None]:
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG")) as source:
            if source.format != expected_format:
                raise HTTPException(415, "Görsel biçimi Content-Type ile uyuşmuyor.")
            if source.width * source.height > MAX_PIXELS:
                raise HTTPException(413, "Görsel en fazla 16 milyon piksel olabilir.")
            if getattr(source, "n_frames", 1) != 1:
                raise HTTPException(422, "Tek kareli bir pasaport görseli gönderin.")
            # Decode and orient before passing the pixels to the OCR model.
            image = ImageOps.exif_transpose(source).convert("RGB")
    except Image.DecompressionBombError as exc:
        raise HTTPException(413, "Görsel çözünürlüğü çok yüksek.") from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise HTTPException(422, "PNG veya JPEG görseli okunamadı.") from exc

    try:
        return extract(image)
    except OcrUnavailable as exc:
        raise HTTPException(503, "OCR çalıştırılamadı. Tesseract kurulumunu kontrol edin.") from exc
    finally:
        image.close()


@app.post(
    "/v1/passports/extract",
    response_model=Passport,
    summary="Pasaport görselini oku",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                mime: {"schema": {"type": "string", "format": "binary"}}
                for mime in IMAGE_TYPES
            },
        }
    },
    responses={
        413: {"description": "Boyut sınırı aşıldı"},
        415: {"description": "Desteklenmeyen dosya türü"},
        422: {"description": "Görsel okunamadı"},
        503: {"description": "OCR kullanılamıyor"},
    },
)
async def extract_passport(request: Request) -> dict[str, str | None]:
    media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if media_type not in IMAGE_TYPES:
        raise HTTPException(415, "Dosyayı image/png veya image/jpeg olarak gönderin.")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Dosya en fazla 8 MiB olabilir.")
        data.extend(chunk)
    return await run_in_threadpool(read_passport, data, IMAGE_TYPES[media_type])
