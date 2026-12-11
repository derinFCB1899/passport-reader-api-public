"""Small, explicit deployment configuration. The HTTP client can select only enabled IDs."""

import os
from dataclasses import dataclass

OCR_ID = "tesseract-td3"


@dataclass(frozen=True)
class Weights:
    repo: str
    revision: str


QWEN_2B = Weights("Qwen/Qwen3-VL-2B-Instruct", "89644892e4d85e24eaac8bacfd4f463576704203")
QWEN_8B = Weights("Qwen/Qwen3-VL-8B-Instruct", "0c351dd01ed87e9c1b53cbc748cba10e6187ff3b")
DOCVL = Weights("Chhagan005/Chhagan-DocVL-Qwen3", "06e707ab2d727ac3eb80529d0823ade15ded69d4")
EXPERIMENTS = {
    "qwen3-vl-2b": (QWEN_2B, None),
    "docvl-qwen3-2b": (QWEN_2B, DOCVL),
    "qwen3-vl-8b": (QWEN_8B, None),
}


@dataclass(frozen=True)
class Settings:
    default: str
    enabled: tuple[str, ...]
    device: str
    precision: str
    max_bytes: int
    max_pixels: int

    @classmethod
    def from_env(cls):
        default = os.getenv("PASSPORT_DEFAULT_MODEL", OCR_ID)
        enabled = tuple(dict.fromkeys(x.strip() for x in os.getenv("PASSPORT_MODELS", default).split(",")))
        if default not in enabled or set(enabled).difference([OCR_ID, *EXPERIMENTS]):
            raise ValueError("PASSPORT_MODELS must list known model IDs and include the default")
        device = os.getenv("PASSPORT_DEVICE", "auto")
        precision = os.getenv("PASSPORT_PRECISION", "auto")
        if device not in {"auto", "cpu", "cuda"} or precision not in {"auto", "fp32", "fp16", "bf16", "nf4"}:
            raise ValueError("Invalid PASSPORT_DEVICE or PASSPORT_PRECISION")
        size = int(os.getenv("PASSPORT_MAX_BYTES", 8 * 1024**2))
        pixels = int(os.getenv("PASSPORT_MAX_PIXELS", 16_000_000))
        if size < 1 or pixels < 1:
            raise ValueError("Upload limits must be positive")
        return cls(default, enabled, device, precision, size, pixels)
