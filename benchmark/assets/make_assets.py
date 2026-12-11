#!/usr/bin/env python3
"""Generate the gold assets used by the Dynamsoft skill benchmark.

Everything is drawn locally so the benchmark is reproducible offline and has no
licence entanglement: the images are inputs, the ground truth lives in
``expected.json`` next to them.

Run with an interpreter that has ``qrcode``, ``python-barcode`` and ``Pillow``::

    python make_assets.py
"""

from __future__ import annotations

import json
from pathlib import Path

import qrcode
from barcode import Code128
from barcode.writer import ImageWriter
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent

QR_TEXT = "https://www.dynamsoft.com/benchmark-qr-2026"
CODE128_TEXT = "DSBENCH20260611"

# A syntactically valid TD3 (passport) MRZ: 2 lines x 44 characters, OCR-B charset.
MRZ_LINE1 = ("P<UTO" + "BENCHMARK<<ALEX").ljust(44, "<")
MRZ_LINE2 = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"
MRZ_DOC_NUMBER = "L898902C3"
MRZ_NATIONALITY = "UTO"

FONT_CANDIDATES = [
    "C:/Windows/Fonts/consola.ttf",
    "C:/Windows/Fonts/cour.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/System/Library/Fonts/Menlo.ttc",
]


def load_mono(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    raise SystemExit("no monospace font found; install Consolas or DejaVu Sans Mono")


def make_qr() -> Path:
    out = HERE / "barcode_qr.png"
    qrcode.make(QR_TEXT, box_size=10, border=4).save(out)
    return out


def make_code128() -> Path:
    out = HERE / "barcode_code128"
    Code128(CODE128_TEXT, writer=ImageWriter()).save(str(out), options={"module_height": 18.0})
    written = out.with_suffix(".png")
    # python-barcode always appends .png to the stem we passed.
    if written.exists():
        written.replace(HERE / "barcode_code128.png")
    return HERE / "barcode_code128.png"


def make_document_photo() -> Path:
    """A4-ish page, rotated 7 deg, on a dark desk with a soft shadow."""
    page = Image.new("RGB", (1240, 1754), (252, 252, 250))
    draw = ImageDraw.Draw(page)
    draw.rectangle([60, 60, 1180, 1694], outline=(210, 210, 205), width=3)
    draw.rectangle([110, 110, 620, 150], fill=(70, 70, 70))  # title bar
    font = load_mono(26)
    y = 210
    for i in range(26):
        width = 900 if i % 7 else 620
        draw.rectangle([110, y, 110 + width, y + 14], fill=(178, 178, 178))
        y += 46
    page = page.rotate(7, expand=True, fillcolor=(252, 252, 250), resample=Image.BICUBIC)

    background = Image.new("RGB", (1700, 2200), (86, 88, 92))
    shade = ImageDraw.Draw(background)
    for row in range(2200):
        shade.line([(0, row), (1700, row)], fill=(86 - row // 60, 88 - row // 60, 92 - row // 60))

    shadow = Image.new("RGBA", page.size, (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", page.size, (0, 0, 0, 190)), (0, 0), page.convert("L"))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    background.paste(shadow, (300, 260), shadow)
    background.paste(page, (300, 230))

    out = HERE / "doc_photo.jpg"
    background.save(out, quality=92)
    return out


def make_mrz() -> Path:
    for line in (MRZ_LINE1, MRZ_LINE2):
        if len(line) != 44:
            raise SystemExit(f"MRZ line must be 44 chars, got {len(line)}: {line}")

    width, height = 1160, 420
    image = Image.new("RGB", (width, height), (253, 253, 251))
    draw = ImageDraw.Draw(image)
    font = load_mono(40)
    # Slight top block so the MRZ occupies the lower zone, like a real data page.
    draw.rectangle([40, 40, width - 40, 130], fill=(196, 196, 196))
    draw.rectangle([40, 165, 640, 195], fill=(210, 210, 210))
    for index, line in enumerate((MRZ_LINE1, MRZ_LINE2)):
        draw.text((48, 250 + index * 62), line, font=font, fill=(18, 18, 18))
    out = HERE / "mrz_passport.png"
    image.save(out)
    return out


def main() -> int:
    images = {
        "barcode_qr": make_qr(),
        "barcode_code128": make_code128(),
        "document": make_document_photo(),
        "mrz": make_mrz(),
    }
    expected = {
        "barcode_qr": {"file": images["barcode_qr"].name, "text": QR_TEXT},
        "barcode_code128": {"file": images["barcode_code128"].name, "text": CODE128_TEXT},
        "document": {"file": images["document"].name, "quad_tolerance_px": 24},
        "mrz": {
            "file": images["mrz"].name,
            # The parser reports the TD3 document number under passportNumber;
            # documentNumber is accepted as an alias by the grader.
            "fields": {"passportNumber": MRZ_DOC_NUMBER, "nationality": MRZ_NATIONALITY},
            "raw_lines": [MRZ_LINE1, MRZ_LINE2],
        },
    }
    (HERE / "expected.json").write_text(
        json.dumps(expected, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    for name, path in images.items():
        print(f"wrote {path.name:22} {path.stat().st_size:>7} bytes  ({name})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
