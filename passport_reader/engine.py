"""Read the monospaced, two-line TD3 zone of an upright passport image."""

import io
import os
import re
import shutil
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from functools import partial
from itertools import groupby
from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps


FIELDS = ("given_names", "surname", "passport_number", "nationality", "birth_date", "sex", "expiry_date")
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIGITS = "0123456789"


class OcrUnavailable(RuntimeError):
    """The local OCR executable or its English model could not run."""


def _binary() -> str:
    command = os.environ.get("TESSERACT_CMD") or shutil.which("tesseract")
    if command:
        return command
    windows = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Tesseract-OCR/tesseract.exe"
    if windows.is_file():
        return str(windows)
    raise OcrUnavailable("Install Tesseract with eng.traineddata or set TESSERACT_CMD")


def _runs(values, active):
    for included, indices in groupby(range(len(values)), key=lambda index: active(values[index])):
        if included:
            indices = list(indices)
            yield indices[0], indices[-1] + 1


@dataclass(frozen=True)
class Row:
    top: int
    bottom: int
    first: float  # centre of the first character cell
    pitch: float

    def box(self, start, stop):
        return (round(self.first + (start - 0.5) * self.pitch), self.top,
                round(self.first + (stop - 0.5) * self.pitch), self.bottom)


def _rows(mask):
    """Look for the 44 equally spaced glyphs. Reject layouts with ambiguous row order."""
    w, h = mask.size
    densities = mask.resize((1, h), Image.Resampling.BOX).tobytes()
    result = []
    for top, bottom in _runs(densities, lambda v: 4 < v < 165):
        if not (7 <= bottom - top <= w / 22):
            continue
        strip = mask.crop((0, top, w, bottom))
        columns = strip.resize((w, 1), Image.Resampling.BOX).tobytes()
        centres = [(a + b - 1) / 2 for a, b in _runs(columns, lambda v: v > 28) if b - a >= 3]
        if not 35 <= len(centres) <= 60:
            continue
        first = centres[0]
        pitch = (centres[-1] - first) / 43
        if not (w / 100 < pitch < w / 43):
            continue
        positions = [(x - first) / pitch for x in centres]
        aligned_cells = {round(p) for p in positions if abs(p - round(p)) <= 0.23}
        if len(aligned_cells) >= 34:
            result.append(Row(top, bottom, first, pitch))
    if len(result) == 2:
        upper, lower = result
        if (lower.top - upper.bottom > 4 * upper.pitch or abs(upper.first - lower.first) > upper.pitch / 2
                or abs(upper.pitch - lower.pitch) > 0.035 * upper.pitch):
            return []
    return result if len(result) <= 2 else []


def _filler_shape(cell):
    """Locate a visible '<' by its two arms and left-facing vertex."""
    cell = cell.crop(cell.getbbox())
    averages = []
    for start, stop in ((0, 0.3), (0.38, 0.62), (0.7, 1)):
        band = cell.crop((0, round(start * cell.height), cell.width, round(stop * cell.height)))
        profile = band.resize((cell.width, 1), Image.Resampling.BOX).tobytes()
        averages.append(sum(i * v for i, v in enumerate(profile)) / max(1, sum(profile)))
    score = (min(averages[0], averages[2]) - averages[1]) / cell.width
    return score, cell.resize((12, 12), Image.Resampling.BILINEAR)


def _fillers(mask, row):
    cells = [mask.crop(row.box(i, i + 1)) for i in range(44)]
    shapes = [_filler_shape(c) if c.getbbox() else None for c in cells]
    # TD3 padding repeats the same printed glyph. Matching repeated shapes helps
    # distinguish a chevron from curved letters such as C or K.
    candidates = [item[1] for item in shapes if item and item[0] > 0.30]
    if len(candidates) < 3:
        return set()

    def close(a, b):
        return sum(ImageChops.difference(a, b).tobytes()) / 144 < 47

    reference = max(candidates, key=lambda a: sum(close(a, b) for b in candidates))
    if sum(close(reference, b) for b in candidates) < 3:
        return set()
    return {i for i, item in enumerate(shapes) if item and item[0] > 0.25 and close(reference, item[1])}


@dataclass(frozen=True)
class Piece:
    field: str
    row: Row
    start: int
    stop: int
    alphabet: str

    def strip(self, view):
        """Use the same crop and initial scale for every OCR recognizer."""
        crop = view.crop(self.row.box(self.start, self.stop))
        return crop.resize((round(crop.width * 44 / crop.height), 44), Image.Resampling.BICUBIC)


def _pieces(rows, mask):
    pieces = []
    if len(rows) == 2:
        upper = rows[0]
        marks = _fillers(mask, upper)
        # Include the neighbouring issuer code to give Tesseract word context.
        pieces.append(Piece("marker", upper, 0, 5, LETTERS))
        if 43 in marks:
            groups = []
            start = 5
            for i in range(5, 44):
                if i in marks:
                    if start < i:
                        groups.append((start, i))
                    start = i + 1
            # The first double '<' separates surname and given names.
            split = next((i for i in range(5, 43) if {i, i + 1} <= marks), None)
            if split is not None:
                for start, stop in groups:
                    name = "surname" if start < split else "given_names"
                    pieces.append(Piece(name, upper, start, stop, LETTERS))
    lower = rows[-1]
    marks = _fillers(mask, lower)
    # Reject a shortened/extended number whose check digit occupies optional data.
    # For trailing padding the three checksum weights contribute zero.
    number_end = next((i for i in range(9) if i in marks), 9)
    if number_end and 9 not in marks and all(i in marks for i in range(number_end, 9)):
        if number_end == 9:
            pieces.append(Piece("number_checked", lower, 0, 10, LETTERS + DIGITS))
        else:
            pieces.extend([Piece("number", lower, 0, number_end, LETTERS + DIGITS),
                           Piece("number_digit", lower, 9, 10, DIGITS)])
    nat_end = next((i for i in range(10, 13) if i in marks), 13)
    if nat_end > 10 and all(i in marks for i in range(nat_end, 13)):
        pieces.append(Piece("nationality", lower, 10, nat_end, LETTERS))
    if 20 not in marks:
        pieces.append(Piece("sex", lower, 20, 21, LETTERS))
    pieces.extend([Piece("birth_date", lower, 13, 20, DIGITS),
                   Piece("expiry_date", lower, 21, 28, DIGITS)])
    return pieces


def accepted_text(piece, value, confidence):
    """Apply fixed field gates. Confidence is a score on the recognizer's 0–100 scale."""
    threshold = 60 if piece.alphabet == LETTERS else 35
    if (len(value) == piece.stop - piece.start and confidence >= threshold
            and all(char in piece.alphabet for char in value)):
        return value
    return None


def _recognize(binary, view, pieces, *, tessdata_dir=None, accept=accepted_text):
    """Read each field in its own row. Keep word confidence and exact cell count."""
    results = {}
    for alphabet, group in groupby(sorted(pieces, key=lambda p: p.alphabet), key=lambda p: p.alphabet):
        group = list(group)
        strips = [piece.strip(view) for piece in group]
        spacing = 86
        sheet = Image.new("L", (max(im.width for im in strips) + 56, len(group) * spacing), 255)
        for index, strip in enumerate(strips):
            sheet.paste(strip, (28, spacing * index + 20))
        stream = io.BytesIO()
        sheet.save(stream, "PNG")
        command = [binary, "stdin", "stdout"]
        if tessdata_dir is not None:
            command.extend(["--tessdata-dir", str(tessdata_dir)])
        command.extend(["-l", "eng", "--oem", "1", "--psm", "6",
                        "-c", "tessedit_char_whitelist=" + alphabet, "tsv"])
        try:
            proc = subprocess.run(command, input=stream.getvalue(), capture_output=True, timeout=10, check=True)
        except (OSError, subprocess.SubprocessError) as error:
            raise OcrUnavailable("Tesseract could not read the image") from error
        words = defaultdict(list)
        for line in proc.stdout.decode("utf-8").splitlines()[1:]:
            record = line.split("\t", 11)
            if len(record) == 12 and record[0] == "5":
                index = (int(record[7]) + int(record[9]) // 2) // spacing
                words[index].append((record[11].strip(), float(record[10]), int(record[6])))
        for index, piece in enumerate(group):
            tokens = words[index]
            value = "".join(t[0] for t in tokens)
            if piece.field == "marker":
                # A leading P must start in the first of the five cells.
                first_cell_end = 28 + strips[index].width / 5
                results[piece] = "P" if value.startswith("P") and tokens[0][2] < first_cell_end else None
                continue
            confidence = min((t[1] for t in tokens), default=-1)
            results[piece] = accept(piece, value, confidence)
    return results


def tesseract_recognizer(tessdata_dir=None):
    """Bind one recognizer to a weight directory without changing process state."""
    return partial(_recognize, _binary(), tessdata_dir=tessdata_dir)


def _checked(value, digit):
    alphabet = DIGITS + LETTERS
    if not value or not digit or len(digit) != 1 or digit not in DIGITS or any(c not in alphabet + "<" for c in value):
        return False
    total = sum((0 if char == "<" else alphabet.index(char)) * (7, 3, 1)[i % 3]
                for i, char in enumerate(value))
    return total % 10 == int(digit)


def _date(raw):
    if not raw or not re.fullmatch(r"[0-9]{7}", raw) or not _checked(raw[:6], raw[6]):
        return None
    try:
        # 2000 permits leap day in YY=00. This only tests calendar possibility.
        date(2000 + int(raw[:2]), int(raw[2:4]), int(raw[4:6]))
    except ValueError:
        return None
    return raw[:6]


def _validated(values, row_count):
    """Validate each OCR field, keeping YYMMDD exactly as it was printed."""
    fields = dict.fromkeys(FIELDS)
    if row_count == 2 and values.get("marker") != "P":
        return fields
    raw = values.get("number_checked")
    number, digit = (raw[:9], raw[9]) if raw else (values.get("number"), values.get("number_digit"))
    if number and _checked(number.ljust(9, "<"), digit):
        fields["passport_number"] = number
    fields["birth_date"] = _date(values.get("birth_date"))
    fields["expiry_date"] = _date(values.get("expiry_date"))
    if row_count == 1 and not all(fields[k] for k in ("birth_date", "expiry_date", "passport_number")):
        return dict.fromkeys(FIELDS)
    fields["given_names"] = values.get("given_names")
    fields["surname"] = values.get("surname")
    fields["nationality"] = values.get("nationality")
    fields["sex"] = values.get("sex") if values.get("sex") in ("M", "F") else None
    return fields


def _read(recognizer, view, mask):
    rows = _rows(mask)
    if not rows:
        return dict.fromkeys(FIELDS)
    pieces = _pieces(rows, mask)
    readings = recognizer(view, pieces)
    grouped = defaultdict(list)
    for piece, text in readings.items():
        grouped[piece.field].append(text)
    values = {field: " ".join(items) if all(items) else None for field, items in grouped.items()}
    return _validated(values, len(rows))


def extract(image: Image.Image, *, recognizer=None) -> dict[str, str | None]:
    """Return agreed, validated MRZ values. Dates preserve their printed YYMMDD."""
    if recognizer is None:
        recognizer = tesseract_recognizer()
    gray = ImageOps.exif_transpose(image).convert("L")
    # The upright data page places its two MRZ lines at the bottom. Exclude the
    # portrait and most visual fields before looking for a fixed-width grid.
    gray = gray.crop((0, gray.height // 2, gray.width, gray.height))
    target_width = min(1200, round(1500 * gray.width / gray.height))
    if target_width < 150 or gray.height < 8:
        return dict.fromkeys(FIELDS)
    gray = gray.resize((target_width, max(1, round(gray.height * target_width / gray.width))), Image.Resampling.LANCZOS)
    contrast = ImageChops.subtract(gray.filter(ImageFilter.BoxBlur(max(4, target_width // 100))), gray)
    first = _read(recognizer, gray, contrast.point(lambda v: 255 if v > 40 else 0))
    enhanced = ImageEnhance.Contrast(gray).enhance(1.3)
    second = _read(recognizer, enhanced, contrast.point(lambda v: 255 if v > 42 else 0))
    return {k: first[k] if first[k] == second[k] else None for k in FIELDS}
