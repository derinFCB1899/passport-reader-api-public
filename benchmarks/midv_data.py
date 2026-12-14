"""MIDV-2020, Zenodo 18786808. Only public mock passport records are evaluated."""

import hashlib
import io
import json
import tarfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageOps

MIDV_URL = "https://zenodo.org/records/18786808/files/"
MIDV_ARCHIVES = {
    "templates": (863293440, "5bf6bd22df4808d4c8df9500e01f4f0a"),
    "photo": (4002467840, "e716b2044a0af872cb21c9dc2f51d752"),
}
PASSPORTS = ("aze_passport", "grc_passport", "lva_passport", "srb_passport")
PILOT = ("00", "40", "55", "65", "80")
EXCLUDED = {"aze_passport/53": "short_mrz", "lva_passport/92": "missing_number"}


def midv_archive(folder, name):
    """Cache a fixed public archive. Check the publisher's digest before opening it."""
    size, checksum = MIDV_ARCHIVES[name]
    dest = Path(folder) / (name + ".tar")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        part = dest.with_suffix(".tar.part")
        for attempt in range(4):
            start = part.stat().st_size if part.exists() else 0
            if start == size:
                break
            request = urllib.request.Request(MIDV_URL + dest.name + "?download=1")
            if start:
                request.add_header("Range", f"bytes={start}-")
            try:
                with urllib.request.urlopen(request, timeout=90) as response:
                    mode = "ab" if response.status == 206 else "wb"
                    with part.open(mode) as out:
                        for chunk in iter(lambda: response.read(2**20), b""):
                            out.write(chunk)
                if part.stat().st_size == size:
                    break
            except OSError:
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt)
        src = part
    else:
        src = dest
    digest = hashlib.md5()
    with src.open("rb") as f:
        for chunk in iter(lambda: f.read(2**20), b""):
            digest.update(chunk)
    if src.stat().st_size != size or digest.hexdigest() != checksum:
        raise ValueError(f"Archive verification failed: {src}. Download a fresh copy.")
    if src != dest:
        src.replace(dest)
    return dest


def midv_annotations(archive):
    """Read VIA JSON metadata without extracting files or reading image pixels."""
    data = {}
    for entry in archive:
        if not entry.name.startswith("annotations/") or not entry.name.endswith(".json"):
            continue
        if not entry.isfile() or entry.size > 8_000_000:
            raise ValueError("Unexpected MIDV metadata")
        doc = json.load(archive.extractfile(entry))
        group = Path(entry.name).stem
        for record in doc.get("_via_img_metadata", doc).values():
            key = group + "/" + Path(record["filename"]).stem
            if key in data:
                raise ValueError(f"Duplicate MIDV record {key}")
            data[key] = record
        if len(data) == 1000:
            break
    return data


def midv_regions(record):
    return {r["region_attributes"]["field_name"]: r for r in record["regions"]
            if r["region_attributes"].get("field_name")}


def midv_reference(record):
    fields = midv_regions(record)
    return tuple(fields[f"mrz_line{i}"]["region_attributes"]["value"].strip() for i in range(2))


def photo_condition(number):
    # Photo IDs differ from the video clip numbering in the paper.
    return ("perspective", "perspective", "text", "keyboard", "outdoors", "table",
            "glare", "low_light", "low_light", "cloth")[int(number) // 10]


def midv_split(keys):
    """Keep all captures of a document together, with both camera types in validation."""
    splits = {"pilot": [], "validation": [], "test": []}
    for group in PASSPORTS:
        for i in range(100):
            num = f"{i:02d}"
            key = f"{group}/{num}"
            if key in EXCLUDED:
                continue
            if key not in keys:
                raise ValueError(f"Missing MIDV passport {key}")
            # Two captures per ten-image block. Neither offset occurs in the pilot.
            stage = "pilot" if num in PILOT else "validation" if i % 10 in (1, 7) else "test"
            splits[stage].append(key)
    return splits


def midv_image(archive, key):
    member = archive.getmember("images/" + key + ".jpg")
    if not member.isfile() or not 0 < member.size < 25_000_000:
        raise ValueError(f"Unexpected image member {key}")
    with archive.extractfile(member) as src, Image.open(io.BytesIO(src.read())) as im:
        return ImageOps.exif_transpose(im).convert("RGB")


def midv_photo_subset(folder, templates, chosen):
    """Fetch the pilot via HTTP byte ranges. Validate each TAR header before using its image."""
    cache = Path(folder) / "pilot_camera"
    cache.mkdir(parents=True, exist_ok=True)

    def read_range(offset, count, target):
        if target.is_file() and target.stat().st_size == count:
            return target.read_bytes()
        last = offset + count - 1
        request = urllib.request.Request(MIDV_URL + "photo.tar?download=1",
                                         headers={"Range": f"bytes={offset}-{last}"})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    expected = f"bytes {offset}-{last}/{MIDV_ARCHIVES['photo'][0]}"
                    if response.status != 206 or response.getheader("Content-Range") != expected:
                        raise ValueError("Byte ranges unavailable. Use the full verified photo.tar.")
                    data = response.read(count)
                if len(data) != count:
                    raise OSError("Truncated MIDV photo range")
                target.write_bytes(data)
                return data
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(3 * (attempt + 1))

    # This specific Zenodo release has the same image order in both uncompressed TARs.
    # VIA stores each JPEG byte size, so no need to download 4 GB for 20 photos.
    prefix = read_range(0, 642560, cache / "metadata.tarpart")
    with tarfile.open(fileobj=io.BytesIO(prefix), mode="r:") as source:
        meta = midv_annotations(source)
    pos = len(prefix) - 512  # start of the first country directory header
    spans = {}
    for entry in templates.getmembers():
        if entry.name.startswith("images/") and entry.isdir():
            pos += 512
        elif entry.name.startswith("images/") and entry.isfile():
            key = entry.name.removeprefix("images/").removesuffix(".jpg")
            size = meta[key]["size"]
            if key in chosen:
                spans[key] = (pos, size)
            pos += 512 + ((size + 511) // 512) * 512
            if len(spans) == len(chosen):
                break

    def load(key):
        pos, size = spans[key]
        data = read_range(pos, 512 + size, cache / (key.replace("/", "_") + ".tarpart"))
        item = tarfile.TarInfo.frombuf(data[:512], "utf-8", "strict")
        if not item.isfile() or item.name != "images/" + key + ".jpg" or item.size != size:
            raise ValueError(f"Photo header mismatch for {key}. Use the full archive.")
        return key, data[512:]

    with ThreadPoolExecutor(max_workers=3) as pool:
        return meta, dict(pool.map(load, chosen))


def rectify_midv(image, record, size):
    """Map template pixels to the photographed quadrilateral, ordered TL, TR, BR, BL."""
    import numpy as np
    shape = midv_regions(record)["doc_quad"]["shape_attributes"]
    w, h = size
    matrix, targets = [], []
    for (x, y), u, v in zip(((0, 0), (w, 0), (w, h), (0, h)),
                            shape["all_points_x"], shape["all_points_y"], strict=True):
        matrix.extend([[x,y,1,0,0,0,-x*u,-y*u], [0,0,0,x,y,1,-x*v,-y*v]])
        targets.extend([u, v])
    transform = np.linalg.solve(matrix, targets)
    return image.transform(size, Image.Transform.PERSPECTIVE, transform, Image.Resampling.BICUBIC)


def midv_lines(image, record):
    """The reader sees two unmodified RGB line crops, with a small common margin."""
    regions = midv_regions(record)
    lines = []
    for i in range(2):
        shape = regions[f"mrz_line{i}"]["shape_attributes"]
        x, y, w, h = (shape[k] for k in ("x", "y", "width", "height"))
        pad = round(0.32 * h)
        lines.append(image.crop((max(0, x-pad), max(0, y-pad),
                                 min(image.width, x+w+pad), min(image.height, y+h+pad))))
    return tuple(lines)


def prepare_midv(folder, split="pilot", photos=False):
    """Load only selected crops into memory. Annotations are never passed to a recognizer."""
    from contextlib import ExitStack

    with ExitStack() as stack:
        templates = stack.enter_context(tarfile.open(midv_archive(folder, "templates"), "r:"))
        data = midv_annotations(templates)
        chosen = midv_split(data)[split]
        subset = photos and split == "pilot" and not (Path(folder) / "photo.tar").exists()
        if subset:
            photo_meta, cropped_files = midv_photo_subset(folder, templates, chosen)
        elif photos:
            camera = stack.enter_context(tarfile.open(midv_archive(folder, "photo"), "r:"))
            photo_meta = midv_annotations(camera)
        cases = []
        for key in chosen:
            template = midv_image(templates, key)
            record = data[key]
            case = {"key": key, "reference": midv_reference(record)}
            cases.append(dict(case, view="template", condition="clean", lines=midv_lines(template, record)))
            if photos:
                if subset:
                    with Image.open(io.BytesIO(cropped_files[key])) as jpg:
                        source = ImageOps.exif_transpose(jpg).convert("RGB")
                else:
                    source = midv_image(camera, key)
                image = rectify_midv(source, photo_meta[key], template.size)
                cases.append(dict(case, view="photo", condition=photo_condition(key.split("/")[1]),
                                  lines=midv_lines(image, record)))
    return cases
