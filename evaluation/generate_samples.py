"""Rebuild the fictional test images. The official specimen JPGs are separate."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


SAMPLES = Path(__file__).parent / "samples"
PROFILES = {
    "kaya": (
        ("KAYA", "LARA", "XK4836729", "UTO", "930615", "F", "320831"),
        "P<UTOKAYA<<LARA".ljust(44, "<"),
        "XK48367290UTO9306152F3208313<<<<<<<<<<<<<<02",
    ),
    "demir": (
        ("DEMIR", "CAN EFE", "TA7953268", "UTO", "880929", "M", "300214"),
        "P<UTODEMIR<<CAN<EFE".ljust(44, "<"),
        "TA79532681UTO8809298M3002142<<<<<<<<<<<<<<02",
    ),
}


def specimen(profile, font_path):
    fields, line1, line2 = profile
    image = Image.new("RGB", (1560, 960), "white")
    draw = ImageDraw.Draw(image)
    font = lambda size: ImageFont.truetype(font_path, size)
    draw.text((50, 30), "OCR TEST SPECIMEN", font=font(50), fill="#193740")
    draw.text((50, 115), "Fictional TD3 data / Utopia", font=font(28), fill="black")
    labels = ("Surname", "Given names", "Passport No.", "Nationality", "Birth (YYMMDD)", "Sex", "Expiry (YYMMDD)")
    for index, (label, value) in enumerate(zip(labels, fields, strict=True)):
        x, y = 50 + index % 2 * 615, 210 + index // 2 * 112
        draw.text((x, y), label, font=font(24), fill="#404e55")
        draw.text((x, y + 32), value, font=font(40), fill="black")
    draw.text((50, 760), line1, font=font(50), fill="black")
    draw.text((50, 836), line2, font=font(50), fill="black")
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default = "consola.ttf" if Path("C:/Windows/Fonts/consola.ttf").exists() else "DejaVuSansMono.ttf"
    parser.add_argument("--font", default=default, help="Path to a monospace TrueType font")
    args = parser.parse_args()
    SAMPLES.mkdir(exist_ok=True)
    kaya = specimen(PROFILES["kaya"], args.font)
    kaya.save(SAMPLES / "kaya.png")
    demir = specimen(PROFILES["demir"], args.font)
    demir.save(SAMPLES / "demir.png")
    degraded = demir.resize((780, 480), Image.Resampling.LANCZOS)
    degraded.filter(ImageFilter.GaussianBlur(0.65)).save(SAMPLES / "demir-blur.jpg", quality=55)

    hidden_names = kaya.copy()
    mask = ImageDraw.Draw(hidden_names)
    mask.rectangle((35, 235, 1250, 315), fill="#313131")
    mask.rectangle((35, 746, 1520, 830), fill="#313131")
    hidden_names.save(SAMPLES / "kaya-names-hidden.png")
    visible_text = kaya.copy()
    ImageDraw.Draw(visible_text).rectangle((35, 746, 1520, 918), fill="#313131")
    visible_text.save(SAMPLES / "kaya-visual-zone.png")
    Image.new("RGB", (1560, 960), "white").save(SAMPLES / "blank.png")


if __name__ == "__main__":
    main()
