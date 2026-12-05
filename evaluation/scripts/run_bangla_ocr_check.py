#!/usr/bin/env python3
"""Optional Bangla OCR check: does adding Bangla ("eng+ben") help Bangla text WITHOUT hurting English?

    cd backend && python ../evaluation/scripts/run_bangla_ocr_check.py [--font /path/to/font-with-bengali.ttf]

Renders short English-only and Bangla+English lines (synthetic, one font) to images and OCRs each with Tesseract "eng" and "eng+ben".
Reports character-level similarity to the known text. Needs the Bangla data (apt install tesseract-ocr-ben) and a font with Bengali glyphs
(FreeSerif ships with Debian/Ubuntu's fonts-freefont-ttf). Small and synthetic: it shows whether the option works, not real-world accuracy.
"""
import argparse
import json
import sys
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
import pymupdf
import pytesseract
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("--font", default="/usr/share/fonts/truetype/freefont/FreeSerif.ttf")
ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "reports" / "m8_bangla_ocr_check.json"))
args = ap.parse_args()

ENGLISH = ["Invoice No: INV-2026-0142", "Supplier: Zenith Trading Limited", "Total Payable 48,250.00 BDT", "Steel shelving unit 4 x 1,200.00 = 4,800.00"]
BANGLA = ["চালান নম্বর: ১২৩৪৫", "সরবরাহকারী: জেনিথ ট্রেডিং লিমিটেড", "মোট প্রদেয় টাকা", "ধন্যবাদ আপনার ব্যবসার জন্য"]
langs = pytesseract.get_languages(config="")
if "ben" not in langs:
    print("Bangla data (ben) is not installed: NOT MEASURED. Install it with: apt install tesseract-ocr-ben")
    sys.exit(2)


def render(text: str) -> Image.Image:
    doc = pymupdf.open()
    page = doc.new_page(width=700, height=90)
    page.insert_font("F0", args.font)
    page.insert_text((20, 55), text, fontname="F0", fontsize=26)
    pix = page.get_pixmap(dpi=200)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def sim(a: str, b: str) -> float:
    norm = lambda s: "".join(s.split())  # noqa: E731
    return SequenceMatcher(None, norm(a), norm(b)).ratio()


rows = []
for kind, lines in (("english", ENGLISH), ("bangla", BANGLA)):
    for line in lines:
        img = render(line)
        row = {"kind": kind, "truth": line}
        for lang in ("eng", "eng+ben"):
            got = pytesseract.image_to_string(img, lang=lang, config="--oem 1 --psm 7").strip()
            row[lang] = {"text": got, "similarity": round(sim(got, line), 3)}
        rows.append(row)
summary = {k: {lang: round(sum(r[lang]["similarity"] for r in rows if r["kind"] == k) / sum(r["kind"] == k for r in rows), 3) for lang in ("eng", "eng+ben")} for k in ("english", "bangla")}
report = {"synthetic": True, "tesseract_langs_installed_include_ben": True, "mean_character_similarity": summary, "lines": rows}
Path(args.out).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps(summary, indent=1))
for r in rows:
    print(r["kind"], "|", r["truth"], "| eng:", r["eng"]["text"], "| eng+ben:", r["eng+ben"]["text"])
