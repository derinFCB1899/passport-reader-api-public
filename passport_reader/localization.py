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
    """Try page rectification first and direct detection for obscured borders."""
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
            views = []
            for margin in (1., .88):
                for line in lines:
                    center = (line + line[[3, 2, 1, 0]]) / 2
                    q = center + margin * (line - center)
                    views.append(warp_line(gray, q, LINE_W, LINE_H, flip=flip))
            yield views, lines, flip
