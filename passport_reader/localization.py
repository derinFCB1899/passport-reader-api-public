"""Find page boundaries and rectify TD3 line candidates using image pixels only."""
import cv2
import numpy as np
from fastmrz.detector import find_candidates, refine_candidate, warp_line
from fastmrz.recognizer import LINE_H, LINE_W


def page_corners(gray):
    """Rank convex page outlines, keeping the long edge horizontal in the warp."""
    h, w = gray.shape
    scale = min(1.0, 1100 / max(w, h))
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    smooth = cv2.GaussianBlur(small, (5, 5), 0)
    edges = cv2.Canny(smooth, 28, 85)
    kernel = np.ones((5, 5), np.uint8)
    masks = [cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel),
             cv2.threshold(smooth, 0, 255, cv2.THRESH_OTSU)[1]]
    for threshold in np.percentile(smooth, [60, 80]):
        masks.append(cv2.threshold(smooth, threshold, 255, cv2.THRESH_BINARY)[1])
    options = []
    for mask in masks:
        contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:12]:
            hull = cv2.convexHull(contour)
            area = cv2.contourArea(hull) / small.size
            if not 0.035 < area < 0.97:
                continue
            for epsilon in (.015, .03, .055):
                approx = cv2.approxPolyDP(hull, epsilon * cv2.arcLength(hull, True), True)
                if len(approx) == 4:
                    break
            if len(approx) != 4:
                continue
            pts = approx[:, 0].astype(np.float32)
            sides = np.roll(pts, -1, axis=0) - pts
            lengths = np.linalg.norm(sides, axis=1)
            unit = sides / lengths[:, None]
            skew = abs((unit * np.roll(unit, -1, axis=0)).sum(1)).max()
            if skew > .65 or min(lengths / np.roll(lengths, 2)) < .5:
                continue
            a, b = lengths[::2].mean(), lengths[1::2].mean()
            ratio = max(a, b) / min(a, b)
            if not 1.05 < ratio < 2.5:
                continue
            if a < b:
                pts = np.roll(pts, -1, axis=0)
            if pts[0, 0] > pts[1, 0]:
                pts = np.roll(pts, -2, axis=0)
            score = area / (1 + skew + abs(ratio - 1.42))
            options.append((score, pts / scale))
    if options:
        return max(options, key=lambda item: item[0])[1]
    return None


def rectify(gray, corners):
    dst = np.float32([[0, 0], [1440, 0], [1440, 1020], [0, 1020]])
    matrix = cv2.getPerspectiveTransform(corners, dst)
    return cv2.warpPerspective(gray, matrix, (1440, 1020), borderValue=255)


def regions(gray):
    """Return candidate pairs at the original operating points."""
    if min(gray.shape) < 80 or max(gray.shape) > 12 * min(gray.shape):
        return
    corners = page_corners(gray)
    yield gray, "rotated", find_candidates(gray, long_sides=(1024, 1600), iso=True, smear=9, max_candidates=4)
    yield gray, "direct", find_candidates(gray, long_sides=(1024, 1600), max_candidates=4)
    if corners is not None:
        page = rectify(gray, corners)
        yield page, "page", find_candidates(page, long_sides=(1024, 1440), rotations=(0,), max_candidates=3)
    yield gray, "fine", find_candidates(gray, long_sides=(1280, 2100), iso=True, smear=13, max_candidates=3)


def visual_page(gray, lines, flip):
    """Align an approximate page around the observed MRZ without using country templates."""
    first = lines[0][[2, 3, 0, 1]] if flip else lines[0]
    left = (first[0] + first[3]) / 2
    right = (first[1] + first[2]) / 2
    dx, dy = right - left
    normal = np.float32([-dy, dx])
    src = np.float32([left, right, left + normal])
    dst = np.float32([[55, 831], [1385, 831], [55, 2161]])
    return cv2.warpAffine(gray, cv2.getAffineTransform(src, dst), (1440, 1020), borderValue=255)


def strips(gray, candidate):
    """Two samplings of the same geometry. No character repair or padding."""
    refined = refine_candidate(gray, candidate)
    rows = refined["quads"]
    for flip in (False, True):
        pair = rows[::-1] if flip else rows
        for i in range(len(pair) - 1):
            lines = pair[i:i+2]
            yield sample_pair(gray, lines, flip, (1., .88)), lines, flip


def sample_pair(gray, lines, flip, margins):
    views = []
    for margin in margins:
        for line in lines:
            center = (line + line[[3, 2, 1, 0]]) / 2
            q = center + margin * (line - center)
            views.append(warp_line(gray, q, LINE_W, LINE_H, flip=flip))
    return views


def alternate_outlines(gray, limit=5):
    """Rank page-shaped contours and avoid sampling nearly identical corners."""
    scale = 900 / max(gray.shape)
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    blur = cv2.GaussianBlur(small, (7, 7), 0)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    masks = [cv2.Canny(blur, 15, 45), cv2.Canny(blur, 50, 120)]
    masks.extend((blur > t).astype('uint8') * 255 for t in np.percentile(blur, [35, 48, 60, 72, 82]))
    candidates = []
    for mask in masks:
        closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        contours, _ = cv2.findContours(closed, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:6]:
            hull = cv2.convexHull(contour)
            area = cv2.contourArea(hull) / blur.size
            if not .04 < area < .975:
                continue
            for epsilon in (.012, .023, .04, .065, .095):
                poly = cv2.approxPolyDP(hull, epsilon * cv2.arcLength(hull, True), True)
                if len(poly) <= 4:
                    break
            if len(poly) != 4:
                continue
            q = poly[:, 0].astype(np.float32)
            lengths = np.linalg.norm(np.roll(q, -1, axis=0) - q, axis=1)
            a, b = lengths[::2].mean(), lengths[1::2].mean()
            if min(lengths) < .12 * max(lengths) or max(a, b) > 2.75 * min(a, b):
                continue
            if b > a:
                q = np.roll(q, -1, axis=0)
            score = area / (1 + abs(max(a, b) / min(a, b) - 1.42))
            candidates.append((score, q / scale))
    primary = page_corners(gray)
    choices = [] if primary is None else [primary]
    for _, q in sorted(candidates, key=lambda item: -item[0]):
        if any(np.abs(q - np.roll(p, r, axis=0)).mean() < .01 * max(gray.shape)
               for p in choices for r in (0, 2)):
            continue
        choices.append(q)
        if len(choices) >= limit:
            break
    return choices


def retry_regions(gray):
    """Bound expensive searches to a short sequence after a completely empty read."""
    yield gray, "smaller", find_candidates(gray, long_sides=(760, 920, 1300), smear=15, max_candidates=6)
    for corners in alternate_outlines(gray):
        page = rectify(gray, corners)
        yield page, "outline", find_candidates(page, long_sides=(900, 1300, 1700), smear=17, max_candidates=5)
