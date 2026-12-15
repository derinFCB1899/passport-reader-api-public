"""Evidence from visible TD3 cells when localized reflections obscure part of a row."""
import re

import cv2
import numpy as np

from .localization import sample_pair, visual_page
from .mrz_geometry import _normalize_light
from .reliability import Observations
from .schema import CaptureQuality
from .td3 import read_td3


def glare_mask(strip):
    """Look for unusually bright ink and reduced local contrast, before enhancement."""
    width = strip.shape[1] - 1
    centers = np.rint((np.arange(44) + 1) * width / 45).astype(int)
    cells = strip[5:27, centers[:, None] + np.arange(-6, 7)].transpose(1, 0, 2)
    dark, light = np.percentile(cells, [8, 93], axis=(1, 2))
    contrast = light - dark
    washed = (dark > 155) & (light >= 204) & (contrast < .70 * np.percentile(contrast, 80))
    return washed | ((dark > 130) & (light > 238)) | (dark > 182)


def enhance(strip):
    """Rescale the local detail already present, without reconstructing glyphs."""
    image = strip.astype(np.float32)
    residual = image - cv2.GaussianBlur(image, (0, 0), 5)
    energy = cv2.GaussianBlur(residual**2, (0, 0), 8)
    return np.clip(174 + 65 * residual / np.sqrt(energy + 5), 0, 255).astype(np.uint8)


def consensus(readings, blocked, length=44):
    """Unknowns stay unknown. Require both original views and at least one enhanced view."""
    if any(len(text) != length for text, *_ in readings[:2]):
        return "?" * length
    aligned = [(text, probs) for text, probs, _ in readings if len(text) == length]
    cells = []
    for i in range(length):
        matching = len({text[i] for text, _ in aligned}) == 1
        strong = sum(max(probs[i]) >= .98 for _, probs in aligned) >= 3
        cells.append(aligned[0][0][i] if not blocked[i] and matching and strong else "?")
    return "".join(cells)


def checked_prefix(views, reader, blocked, readings):
    """Isolate the visible prefix at a field boundary. Never shift trailing cells."""
    for stop in (28, 20):
        if blocked[:stop].any() or not blocked[stop:].any():
            continue
        prefix = []
        for view in views:
            crop = view.copy()
            crop[:, round((stop + .5) * (crop.shape[1] - 1) / 45):] = np.median(view)
            prefix.append(crop)
        output = reader(prefix + [enhance(v) for v in prefix])
        text = consensus(output, blocked, stop)
        if "?" not in text and all(row.startswith(text) for row, *_ in readings[:2]):
            return text + "?" * (44 - stop)
    return "?" * 44


def supported_fields(upper, lower):
    if not re.fullmatch(r"P[A-Z<][A-Z<]{3}", upper[:5]):
        return None
    parsed = read_td3(upper, lower)
    checks = parsed.checks
    if not parsed.passport or checks.composite is False:
        return None
    fields = parsed.fields.copy()
    for key in ("surname", "given_names"):
        fields.pop(key, None)
    # Both boundaries must actually be visible. A gap in a name is not a separator.
    family, separator, rest = upper[5:].partition("<<")
    if separator and re.fullmatch(r"[A-Z]+(?:<[A-Z]+)*", family):
        fields["surname"] = family.replace("<", " ")
        given, end, _ = rest.partition("<<<")
        if end and re.fullmatch(r"[A-Z]+(?:<[A-Z]+)*", given):
            fields["given_names"] = given.replace("<", " ")
    return Observations(agreed_mrz_fields=fields, agreed_mrz_checks=checks)


def read_visible(views, reader, masks):
    """Never expose an incomplete MRZ or fill optional cells to make a check pass."""
    upper_mask, lower_mask = masks
    if not (lower_mask[:10].any() or lower_mask[13:20].any() or lower_mask[21:].any()):
        return None
    readings = reader(views + [enhance(v) for v in views] + [_normalize_light(v) for v in views])
    upper = consensus(readings[::2], upper_mask)
    lower = consensus(readings[1::2], lower_mask)
    if upper == "?" * 44:
        upper = checked_prefix(views[::2], reader, upper_mask, readings[::2])
    if "?" in upper[:5]:
        return None
    if lower == "?" * 44:
        lower = checked_prefix(views[1::2], reader, lower_mask, readings[1::2])
    return supported_fields(upper, lower)


class GlareReview:
    """Retain a bounded set of geometries only until the normal reader has finished."""
    def __init__(self):
        self.candidates = []
        self.suspected = None

    def consider(self, page, lines, flip, texts):
        if lines is None:
            return
        score = max(4 * t.startswith("P") + (t.count("<") > 3) + (len(t) == 44)
                    + (len(b) == 44) + (abs(len(t) - 44) < 6)
                    for t, b in zip(texts[::2], texts[1::2]))
        if score < 3 or any(pair is lines and turn == flip for _, _, pair, turn in self.candidates):
            return
        self.candidates.append((score, page, lines, flip))
        self.candidates.sort(key=lambda value: -value[0])
        del self.candidates[4:]

    def quality(self, partial=False):
        return CaptureQuality(
            glare_suspected=self.suspected,
            mrz_readability="partial" if partial else "unreadable" if self.candidates else "unlocated",
            recommendation=("Işık kaynağının açısını değiştirip iki MRZ satırını yansımasız çekin."
                            if self.suspected else "Sayfanın tamamını ve alt iki satırı net biçimde yeniden çekin."))

    def recover(self, reader):
        best = None
        seen = {}
        for _, page, lines, flip in self.candidates:
            views = sample_pair(page, lines[::-1] if flip else lines, flip, (.95, .83))
            masks = [glare_mask(views[i]) | glare_mask(views[i + 2]) for i in (0, 1)]
            if not any(np.any(mask[1:] & mask[:-1]) for mask in masks):
                if self.suspected is None:
                    self.suspected = False
                continue
            self.suspected = True
            obs = read_visible(views, reader, masks)
            if obs is None:
                continue
            fields = obs.agreed_mrz_fields
            if any(key in seen and seen[key] != value for key, value in fields.items()):
                return None
            seen.update(fields)
            if best is None or len(fields) > len(best[0].agreed_mrz_fields):
                best = obs, page, lines, flip
        if best:
            obs, page, lines, flip = best
            obs.quality = self.quality(partial=True)
            return obs, "visible", visual_page(page, lines, flip)
        return None
