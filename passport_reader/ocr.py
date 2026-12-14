"""Two-view Tesseract transcriptions of fixed MRZ cells and labeled VIZ text."""

import hashlib
import io
import os
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps

from . import engine
from .reliability import Observations
from .schema import ModelInfo
from .td3 import read_td3


def _exact_cells(piece, value, _score):
    if len(value) == piece.stop - piece.start and all(c in piece.alphabet for c in value):
        return value
    return None


def _grid(binary, view, mask, tessdata):
    rows = engine._rows(mask)
    if len(rows) != 2:
        return None
    # Each filler is classified from its ink. No padding is inserted to meet a
    # target length. A crop with a missing glyph leaves the cells unknown.
    chars = [["?"] * 44 for _ in rows]
    boundaries = (
        ((0, 2, engine.LETTERS), (2, 5, engine.LETTERS), (5, 44, engine.LETTERS)),
        ((0, 10, engine.LETTERS + engine.DIGITS), (10, 13, engine.LETTERS),
         (13, 20, engine.DIGITS), (20, 21, engine.LETTERS), (21, 28, engine.DIGITS),
         (28, 42, engine.LETTERS + engine.DIGITS), (42, 44, engine.DIGITS)),
    )
    pieces = [engine.Piece("marker", rows[0], 0, 5, engine.LETTERS),
              engine.Piece("tail", rows[1], 38, 44, engine.DIGITS + "<")]
    for index, row in enumerate(rows):
        marks = engine._fillers(mask, row)
        for i in marks:
            chars[index][i] = "<"
        for start, stop, alphabet in boundaries[index]:
            for cell in range(start, stop + 1):
                if cell == stop or cell in marks:
                    if cell > start:
                        pieces.append(engine.Piece(str(index), row, start, cell, alphabet))
                    start = cell + 1
    readings = engine._recognize(binary, view, pieces, tessdata_dir=tessdata, accept=_exact_cells)
    votes = {}
    for piece, text in readings.items():
        if not text:
            continue
        if piece.field == "marker":
            index, start = 0, 0
        elif piece.field == "tail":
            # Optional data can contain letters. Only use this numerical crop
            # when its preceding cells visibly match the classified fillers.
            if set(chars[1][38:42]) != {"<"} or not text.startswith("<<<<"):
                continue
            index, start, text = 1, 42, text[-2:]
        else:
            index, start = int(piece.field), piece.start
        for offset, char in enumerate(text):
            votes.setdefault((index, start + offset), set()).add(char)
    for (index, pos), values in votes.items():
        if chars[index][pos] != "?":
            values.add(chars[index][pos])
        chars[index][pos] = next(iter(values)) if len(values) == 1 else "?"
    return tuple("".join(row) for row in chars)


def _mrz_views(binary, image, tessdata, *, grid=_grid):
    band = image.crop((0, image.height // 2, image.width, image.height))
    width = min(1200, round(1500 * band.width / band.height))
    if width < 150 or band.height < 8:
        return None, None
    band = band.resize((width, max(1, round(band.height * width / band.width))), Image.Resampling.LANCZOS)
    contrast = ImageChops.subtract(band.filter(ImageFilter.BoxBlur(max(4, width // 100))), band)
    return (grid(binary, band, contrast.point(lambda v: 255 if v > 40 else 0), tessdata),
            grid(binary, ImageEnhance.Contrast(band).enhance(1.3),
                  contrast.point(lambda v: 255 if v > 42 else 0), tessdata))


@dataclass(frozen=True)
class TextLine:
    text: str
    x: int
    y: int
    height: int


LABELS = {
    "given name": "given_names", "given names": "given_names",
    "surname": "surname", "passport no": "passport_number", "passport number": "passport_number",
    "nationality": "nationality", "date of birth": "date_of_birth", "birth (yymmdd)": "date_of_birth",
    "sex": "sex", "date of issue": "date_of_issue", "date of expiry": "date_of_expiry",
    "expiry (yymmdd)": "date_of_expiry", "issuing country": "issuing_country",
    "issuing state": "issuing_country", "place of birth": "place_of_birth",
}


def _label(text):
    return LABELS.get(text.casefold().rstrip(" .:"))


def _labeled_values(lines):
    candidates = {}
    for line in lines:
        text = line.text.strip()
        key, separator, inline = text.partition(":")
        name = _label(key)
        if text.casefold() == "passport":
            candidates.setdefault("document_type", set()).add("passport")
        if not name:
            continue
        if separator and inline.strip():
            value = inline.strip()
        else:
            nearby = [s for s in lines if 0 < s.y - line.y <= 3.2 * line.height
                      and abs(s.x - line.x) <= 1.2 * line.height]
            if not nearby:
                continue
            nearest = min(nearby, key=lambda s: s.y)
            if _label(nearest.text.partition(":")[0]):
                continue
            value = nearest.text.strip()
        candidates.setdefault(name, set()).add(value)
    # Keep duplicate or contradictory printed labels ambiguous.
    return {key: next(iter(values)) for key, values in candidates.items() if len(values) == 1}


def read_visual(image: Image.Image, *, binary=None, tessdata_dir=None):
    binary = binary or engine._binary()
    page = image.copy()
    page.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
    stream = io.BytesIO()
    page.save(stream, "PNG")
    cmd = [binary, "stdin", "stdout"]
    if tessdata_dir:
        cmd += ["--tessdata-dir", str(tessdata_dir)]
    cmd += ["-l", "eng", "--oem", "1", "--psm", "11", "tsv"]
    try:
        result = subprocess.run(cmd, input=stream.getvalue(), capture_output=True, timeout=15, check=True)
    except (OSError, subprocess.SubprocessError) as error:
        raise engine.OcrUnavailable("Visual OCR could not run") from error
    groups = {}
    for record in result.stdout.decode("utf-8").splitlines()[1:]:
        parts = record.split("\t", 11)
        if len(parts) == 12 and parts[0] == "5":
            groups.setdefault(tuple(parts[1:5]), []).append(parts)
    lines = [TextLine(" ".join(w[11] for w in words), int(words[0][6]), min(int(w[7]) for w in words),
                      max(int(w[9]) for w in words)) for words in groups.values()]
    return _labeled_values(lines)


def visual_views(page: Image.Image, *, binary=None, tessdata_dir=None):
    """Read the same labels twice, varying resolution and contrast."""
    first = read_visual(page, binary=binary, tessdata_dir=tessdata_dir)
    second_page = page.copy()
    second_page.thumbnail((1300, 1300), Image.Resampling.LANCZOS)
    if second_page.size == page.size and min(page.size) >= 20:
        size = tuple(max(1, round(0.88 * n)) for n in page.size)
        second_page = page.resize(size, Image.Resampling.LANCZOS)
    second = read_visual(ImageEnhance.Contrast(second_page).enhance(1.4),
                         binary=binary, tessdata_dir=tessdata_dir)
    return first, second


class TesseractAdapter:
    def __init__(self, tessdata_dir=None, model_id="tesseract"):
        self.binary = engine._binary()
        try:
            version = subprocess.run([self.binary, "--version"], capture_output=True, text=True,
                                     check=True, timeout=5).stdout.splitlines()[0]
            if tessdata_dir is None:
                result = subprocess.run([self.binary, "--list-langs"], capture_output=True, text=True,
                                        check=True, timeout=5)
                match = re.search(r'"([^"]+)"', result.stdout + result.stderr)
                tessdata_dir = (match.group(1) if match else os.environ.get("TESSDATA_PREFIX")
                                or Path(self.binary).parent / "tessdata")
            self.tessdata = Path(tessdata_dir)
            with (self.tessdata / "eng.traineddata").open("rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
        except (OSError, subprocess.SubprocessError, IndexError, ValueError) as error:
            raise engine.OcrUnavailable("Tesseract and its English LSTM weights are required") from error
        self.info = ModelInfo(id=model_id, revision=f"{version};eng-sha256={digest}")

    def observe(self, image: Image.Image) -> Observations:
        page = ImageOps.exif_transpose(image).convert("L")
        first, second = _mrz_views(self.binary, page, self.tessdata)
        obs = Observations()
        if first and second:
            # Keep cells shared by both observations. A failed check remains
            # visible even when some other field or optional data is obscured.
            agreed = tuple("".join(a if a == b else "?" for a, b in zip(s, t, strict=True))
                           for s, t in zip(first, second, strict=True))
            parsed = read_td3(*agreed)
            if parsed.passport:
                obs.agreed_mrz_fields = parsed.fields
                obs.agreed_mrz_checks = parsed.checks
                if all("?" not in row for row in agreed):
                    obs.mrz = agreed
        obs.visual, obs.visual_confirmed = visual_views(page, binary=self.binary, tessdata_dir=self.tessdata)
        return obs
