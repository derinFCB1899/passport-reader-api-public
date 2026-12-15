"""Locate two lines of monospaced text without relying on an intact page border.

Only pixel positions are fitted to a grid. Missing glyphs never receive a value
from the geometry. The OCR engine must still read the actual image twice.
"""

from itertools import islice

import cv2
import numpy as np

from .localization import sample_pair


def _components(image):
    """Find dark components using a threshold relative to the local background."""
    mean = cv2.boxFilter(image, cv2.CV_32F, (31, 31))
    square = cv2.sqrBoxFilter(image, cv2.CV_32F, (31, 31))
    deviation = np.sqrt(np.maximum(0, square - mean**2))
    ink = (mean - image > np.maximum(.65 * deviation, 7)).astype(np.uint8)
    _, _, stats, _ = cv2.connectedComponentsWithStats(ink)
    x, y, w, h, area = stats.T
    size = np.maximum(w, h)
    keep = ((size >= 7) & (size < 65) & (area > .12 * w * h) &
            (area < .94 * w * h) & (np.minimum(h, w) > .19 * size))
    return np.column_stack((x + w / 2, y + h / 2, size))[keep].astype(np.float32)


def _rows(image):
    components = _components(image)
    if not 30 <= len(components) <= 6000:
        return []
    points = np.ascontiguousarray(components[:, :2])
    lines = cv2.HoughLinesPointSet(points.reshape(-1, 1, 2), 100, 16, -3000, 3000,
                                  5, 0, np.pi, np.pi / 720)
    if lines is None:
        return []
    rows = []
    for _, rho, angle in lines[:, 0]:
        normal = np.float32([np.cos(angle), np.sin(angle)])
        axis = np.array([normal[1], -normal[0]])
        near = components[np.abs(points @ normal - rho) <= 3.5]
        if len(near) < 18:
            continue
        size = np.median(near[:, 2])
        near = near[(near[:, 2] > .52 * size) & (near[:, 2] < 1.7 * size)]
        positions = near[:, :2] @ axis
        order = np.argsort(positions)
        breaks = np.flatnonzero(np.diff(positions[order]) > size * 3.6) + 1
        for part in np.split(order, breaks):
            if len(part) < 18:
                continue
            group = near[part]
            center = group[:, :2].mean(axis=0)
            coord = group[:, :2] @ axis
            steps = np.diff(coord)
            pitch = np.median(steps)
            if pitch < 4 or coord[-1] - coord[0] < 170:
                continue
            if any(np.linalg.norm(center - c) < size * .7 and abs(axis @ e) > .97
                   for c, e, *_ in rows):
                continue
            slots = np.r_[0, np.cumsum(np.clip(np.rint(steps / pitch), 0, 4))]
            if 41 <= len(group) <= 44 and max(steps) < 1.8 * pitch and min(steps) > .32 * pitch:
                slots = np.arange(len(group))
            rows.append((center, axis, group, pitch, slots))
    return rows


def _pairs(image):
    """Prefer two long, nearly parallel rows with similar character spacing."""
    rows = _rows(image)
    pairs = []
    for i, (center, axis, a, pitch, u) in enumerate(rows):
        if not (26 <= len(a) <= 48 and 31 <= u[-1] <= 48):
            continue
        normal = np.array([-axis[1], axis[0]])
        for j, (other, direction, b, step, v) in enumerate(rows):
            if axis @ direction < .992 or not (26 <= len(b) <= 48 and 31 <= v[-1] <= 48):
                continue
            diff = other - center
            if not 1.1 * pitch <= diff @ normal <= 4 * pitch or abs(diff @ axis) > 9 * pitch:
                continue
            if not .74 <= pitch / step <= 1.35:
                continue
            cost = (abs(u[-1] - 43) + abs(v[-1] - 43) + abs(len(a) - 44)
                    + abs(len(b) - 44) + abs(pitch / step - 1) * 10)
            pairs.append((cost, i, j))
    used = []
    for _, i, j in sorted(pairs):
        c, _, a, _, u = rows[i]
        d, _, b, _, v = rows[j]
        if any(np.linalg.norm(c - x) + np.linalg.norm(d - y) < 20 for x, y in used):
            continue
        used.append((c, d))
        yield a, b, u, v


def _windows(row, slots, axis):
    """Try horizontal alignments when letters merge or clutter extends the row."""
    x = row[:, :2] @ axis
    step = (x[-1] - x[0]) / slots[-1]
    size = row[:, 2]
    offset = int(slots[-1]) - 43
    for start in range(min(0, offset), max(0, offset) + 1):
        keep = (slots >= start) & (slots <= start + 43)
        center = .5 * (x[0] + x[-1] + (2 * start - offset) * step)
        penalty = len(slots) - keep.sum() + np.minimum(abs(size[keep] / np.median(size) - 1), .6).sum()
        yield center, penalty, row[keep, :2], slots[keep] - start


def _project(a, b, u, v, scale):
    axis = a[-1, :2] - a[0, :2]
    axis /= np.linalg.norm(axis)
    height = np.median(a[:, 2])
    lower = list(_windows(b, v, axis))
    options = ((c + d + abs(x - y) / height, p, q, i, j)
               for x, c, p, i in _windows(a, u, axis) for y, d, q, j in lower)
    _, p, q, i, j = min(options, key=lambda opt: opt[0])
    grid = np.vstack([np.column_stack((i, i * 0)), np.column_stack((j, j * 0 + 1))])
    matrix, _ = cv2.findHomography(grid.astype(np.float32), np.vstack([p, q]), 0)
    if matrix is None:
        return None
    lines = []
    for y in (0, 1):
        corners = np.float32([[-1, y - .43], [44, y - .43], [44, y + .43], [-1, y + .43]])
        quad = cv2.perspectiveTransform(corners[None], matrix)[0]
        if (not np.isfinite(quad).all() or np.abs(quad).max() > 3000
                or not cv2.isContourConvex(quad) or cv2.contourArea(quad) < 100):
            return None
        lines.append(quad / scale)
    return lines


def _normalize_light(strip):
    """Boost shallow local ink contrast. Never inpaint saturated areas."""
    background = cv2.morphologyEx(strip, cv2.MORPH_CLOSE, np.ones((7, 9), np.uint8))
    ink = cv2.subtract(background, strip).astype(np.float32)
    energy = cv2.blur(ink**2, (17, 31))
    return np.clip(230 - 85 * ink / np.sqrt(energy + 16), 0, 255).astype(np.uint8)


def geometry_views(gray):
    for length in (1650, 1250):
        scale = length / max(gray.shape)
        small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        for pair in islice(_pairs(small), 3):
            lines = _project(*pair, scale)
            if lines is None:
                continue
            for flip in (False, True):
                ordered = lines[::-1] if flip else lines
                wide = sample_pair(gray, ordered, flip, (.95, .83))
                yield gray, lines, flip, wide
                yield gray, lines, flip, sample_pair(gray, ordered, flip, (.74, .67))
                yield gray, lines, flip, [_normalize_light(v) for v in wide]
