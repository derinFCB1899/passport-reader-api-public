"""Render purpose-built fictional records. Run from the repository root."""

import argparse
import hashlib
import json
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


HERE = Path(__file__).resolve().parent
FIELDS = (
    "surname", "given_names", "passport_number", "nationality", "issuing_country",
    "sex", "date_of_birth", "date_of_issue", "date_of_expiry", "place_of_birth",
)
LABELS = (
    "Surname", "Given names", "Passport number", "Nationality", "Issuing country",
    "Sex", "Date of birth", "Date of issue", "Date of expiry", "Place of birth",
)
# Invented profiles. Country codes exercise the parsing contract. Templates are
# deliberately plain worksheets and do not model national document designs.
PROFILES = [
    ("dev-a", "development", ("BELEN", "LINA", "XT4739152", "TUR", "TUR", "F", "1993-06-15", "2021-09-30", "2031-09-29", "IZMIR"), ["clean", "mrz_hidden"]),
    ("val-a", "validation", ("MERAL", "EMRE ALI", "ZF3729645", "TUR", "FRA", "M", "1984-08-19", "2019-08-17", "2029-08-16", "BURSA"), ["clean", "blur_jpeg", "conflict"]),
    ("val-b", "validation", ("LENOIR", "LEA", "YF8253774", "FRA", "FRA", "F", "1997-05-21", "2020-11-05", "2030-11-04", "LILLE"), ["names_hidden"]),
    ("test-a", "test", ("RÉNAL", "ÉVA LOU", "XR5639142", "FRA", "BEL", "F", "1991-04-16", "2022-07-13", "2032-07-12", "ROUEN"), ["clean", "names_hidden", "perspective"]),
    ("test-b", "test", ("AYMER", "MERT", "YD4826371", "TUR", "TUR", "M", "1986-11-23", "2023-03-04", "2033-03-03", "ANKARA"), ["blur_jpeg", "mrz_hidden", "conflict"]),
    ("test-c", "test", ("GRAHAM", "KAI", "ZT7193526", "GBR", "CAN", "M", "1998-08-05", "2024-12-16", "2034-12-15", "YORK"), ["clean", "glare", "rotated"]),
]


def digit(text):
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    return str(sum((0 if c == "<" else alphabet.index(c)) * (7, 3, 1)[i % 3]
                   for i, c in enumerate(text)) % 10)


def mrz(data):
    names = (data["surname"] + "<<" + data["given_names"]).replace(" ", "<")
    names = unicodedata.normalize("NFKD", names).encode("ascii", "ignore").decode()
    first = ("P<" + data["issuing_country"] + names).ljust(44, "<")
    number = data["passport_number"].ljust(9, "<")
    birth = data["date_of_birth"][2:].replace("-", "")
    expiry = data["date_of_expiry"][2:].replace("-", "")
    second = (number + digit(number) + data["nationality"] + birth + digit(birth)
              + data["sex"] + expiry + digit(expiry) + "<" * 14 + "0")
    return [first, second + digit(second[:10] + second[13:20] + second[21:43])]


def render(profile, variant, font_path, layout):
    values = dict(zip(FIELDS, profile, strict=True))
    lines = mrz(values)
    expected = {**values, "document_type": "passport", "mrz": lines}
    unavailable = {}
    image = Image.new("RGB", (1560, 960), "#ffffff")
    draw = ImageDraw.Draw(image)
    fonts = {size: ImageFont.truetype(font_path, size) for size in (28, 38, 48, 50)}
    def write(xy, text, size, fill="black"):
        draw.text(xy, text, fill=fill, font=fonts[size])
    write((50, 25), "PASSPORT   /   FICTIONAL OCR TEST SHEET", 48, "#20343a")
    order = list(range(10)) if layout == 0 else [2, 4, 1, 0, 5, 3, 9, 6, 7, 8]
    for position, index in enumerate(order):
        key = FIELDS[index]
        x, y = 50 + (position % 2) * 740, 125 + (position // 2) * 114
        write((x, y), LABELS[index], 28, "#35474b")
        if variant == "names_hidden" and key in ("surname", "given_names"):
            draw.rectangle((x, y + 34, x + 620, y + 88), fill="#262626")
            expected[key] = None
            unavailable[key] = "obscured"
        elif variant == "conflict" and key == "passport_number":
            write((x, y + 36), "XX1234567", 38)
            expected[key] = None
            unavailable[key] = "conflicting"
        else:
            write((x, y + 36), values[key], 38)
    for row, line in enumerate(lines):
        write((50, 750 + 82 * row), line, 50)
    if variant == "mrz_hidden":
        draw.rectangle((30, 740, 1530, 918), fill="#262626")
        expected["mrz"] = None
        unavailable["mrz"] = "obscured"
    elif variant == "names_hidden":
        x = 50 + round(fonts[50].getlength(lines[0][:5]))
        draw.rectangle((x, 739, 1530, 821), fill="#262626")
        expected["mrz"] = None
        unavailable["mrz"] = "obscured"
    elif variant == "blur_jpeg":
        image = image.resize((780, 480), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))
    elif variant == "perspective":
        image = image.transform(image.size, Image.Transform.PERSPECTIVE,
                                (1.02, 0.012, -12, 0.014, 1.012, -8, 0.000015, 0.00001),
                                Image.Resampling.BICUBIC, fillcolor="white")
    elif variant == "rotated":
        image = image.rotate(4, Image.Resampling.BICUBIC, expand=True, fillcolor="white")
    elif variant == "glare":
        # A wide translucent reflection reduces contrast without erasing glyphs.
        mask = Image.new("L", image.size, 0)
        ImageDraw.Draw(mask).polygon([(380, 0), (600, 0), (1180, 960), (870, 960)], fill=185)
        image = Image.composite(Image.new("RGB", image.size, "white"), image, mask.filter(ImageFilter.GaussianBlur(38)))
    return image, expected, unavailable


def create_dataset(output, font):
    samples = output / "samples"
    samples.mkdir(parents=True, exist_ok=True)
    cases = []
    for layout_id, (group, split, profile, variants) in enumerate(PROFILES):
        for variant in variants:
            image, expected, unavailable = render(profile, variant, font, layout_id % 2)
            suffix = ".jpg" if variant == "blur_jpeg" else ".png"
            path = samples / (group + "-" + variant + suffix)
            image.save(path, **({"quality": 55} if suffix == ".jpg" else {}))
            cases.append(dict(file=path.relative_to(output).as_posix(), group=group, split=split,
                              condition=variant, layout=f"worksheet-{1 + layout_id % 2}",
                              sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                              expected=expected, unavailable=unavailable))
    for split, title in [("validation", "GROCERY LIST"), ("test", "LIBRARY RECEIPT")]:
        image = Image.new("RGB", (900, 700), "white")
        draw = ImageDraw.Draw(image)
        draw.text((32, 40), title, font=ImageFont.truetype(font, 50), fill="black")
        draw.text((32, 180), "Reference 123456789", font=ImageFont.truetype(font, 36), fill="black")
        path = samples / (split + "-negative.png")
        image.save(path)
        keys = (*FIELDS, "document_type", "mrz")
        cases.append(dict(file=path.relative_to(output).as_posix(), group=path.stem, split=split,
                          condition="non_passport", layout="control",
                          sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                          expected=dict.fromkeys(keys), unavailable=dict.fromkeys(keys, "absent")))
    font_file = Path(ImageFont.truetype(font, 28).path)
    manifest = dict(version="sbm-synthetic-td3-v1", font=font_file.name,
                    font_sha256=hashlib.sha256(font_file.read_bytes()).hexdigest(), cases=cases)
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE)
    parser.add_argument("--font", default="consola.ttf" if Path("C:/Windows/Fonts/consola.ttf").is_file() else "DejaVuSansMono.ttf")
    args = parser.parse_args()
    create_dataset(args.output, args.font)
