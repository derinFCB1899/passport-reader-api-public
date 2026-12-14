"""FastMRZ localization and raw CTC transcription. No edits or century heuristics."""
import hashlib
from importlib.metadata import distribution

import cv2
import numpy as np
from fastmrz.recognizer import Recognizer
from PIL import Image

from .engine import OcrUnavailable
from .localization import regions, strips, visual_page
from .ocr import TesseractAdapter, visual_views
from .reliability import Observations
from .schema import ModelInfo
from .td3 import read_td3

WEIGHT_SHA = "a0eb0460d45d30bce02c79d1492c4528ba1b1f9ebcbbcc1f7ccfc3d6edef7318"


def agree(texts):
    """Independently verify lower-row checks on both views before exposing unchecked fields."""
    a, b, c, d = texts
    if not all(len(line) == 44 for line in texts) or b != d:
        return None
    if not a.startswith("P") or not c.startswith("P"):
        return None
    upper = "".join(x if x == y else "?" for x, y in zip(a, c, strict=True))
    parsed = read_td3(upper, b)
    if not parsed.passport or not all(parsed.checks.model_dump().values()):
        return None
    if not all(k in parsed.fields for k in ("passport_number", "date_of_birth", "date_of_expiry")):
        return None
    fields = parsed.fields.copy()
    if not parsed.complete:
        fields.pop("given_names", None)
        fields.pop("surname", None)
    return Observations(mrz=(a, b) if parsed.complete else None, agreed_mrz_fields=fields,
                        agreed_mrz_checks=parsed.checks)


def locate(gray, reader):
    """Prefer a complete, unambiguous read. Do not pool fields from different regions."""
    best = None
    for page, stage, candidates in regions(gray):
        for candidate in candidates:
            if len(candidate["quads"]) != 2:
                continue
            for views, lines, flip in strips(page, candidate):
                texts = [item[0] for item in reader(views)]
                obs = agree(texts)
                if not obs:
                    continue
                if best:
                    prior = best[0].agreed_mrz_fields
                    if any(k in prior and prior[k] != v for k, v in obs.agreed_mrz_fields.items()):
                        return None
                if not best or obs.mrz:
                    best = obs, stage, visual_page(page, lines, flip)
                break
        if best and best[0].mrz:
            break
    return best


class FastAdapter:
    def __init__(self, model_id):
        package = distribution("fastmrz")
        path = package.locate_file("fastmrz/model/mrz_rec.onnx")
        if package.version != "3.1.1" or hashlib.sha256(path.read_bytes()).hexdigest() != WEIGHT_SHA:
            raise OcrUnavailable("Unexpected FastMRZ revision")
        self.visual = TesseractAdapter()
        try:
            self.reader = Recognizer(path)
            self.reader([np.zeros((32, 640), dtype=np.uint8)])
        except cv2.error as error:
            raise OcrUnavailable("FastMRZ startup failed") from error
        self.info = ModelInfo(id=model_id, revision=f"3.1.1;sha256={WEIGHT_SHA};{self.visual.info.revision}")

    def observe(self, image):
        try:
            found = locate(np.asarray(image.convert("L")), self.reader)
        except (cv2.error, np.linalg.LinAlgError) as error:
            raise OcrUnavailable("FastMRZ inference failed") from error
        if not found:
            return Observations()
        obs, _, page = found
        with Image.fromarray(page) as aligned:
            obs.visual, obs.visual_confirmed = visual_views(
                aligned, binary=self.visual.binary, tessdata_dir=self.visual.tessdata)
        return obs
