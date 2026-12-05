"""Independent labelled invoice corpus (Milestone 8).

PURPOSE: measure the extraction pipeline on documents that were NOT produced by the code that was used to
develop the extraction rules (backend/tests/synthetic_invoices.py). This module imports nothing from
`backend/`; it draws real PDFs (ruled and unruled tables, wrapped descriptions, side-by-side header blocks,
credit notes, missing fields, several invoices per file, multi-page tables) and writes a ground-truth JSON
next to every file. Scanned variants are made by rasterising the PDF pages and degrading the images.

HONESTY NOTES (also repeated in evaluation/independent/README.md and the report):
  * The documents are SYNTHETIC. They are written by the same author as the extractor, so they cannot prove
    real-world accuracy. They are "independent" in code and vocabulary, not in authorship.
  * Layouts are split into DEV layouts (used while improving the extractor) and HELD-OUT layouts (written
    after the extractor was frozen; results on them are reported as first measured).
"""

from __future__ import annotations

import io
import json
import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import cv2
import numpy as np
import pymupdf
from PIL import Image

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
PAGE_W, PAGE_H = 595, 842
MARGIN = 45
CENT = Decimal("0.01")

SUPPLIERS = ["Northwind Traders Ltd", "Blue Harbor Supplies LLC", "Meridian Foods Pvt Ltd", "Kestrel Engineering GmbH", "Orchid Textiles Limited",
             "Summit Office Systems Inc", "Delta River Logistics Ltd", "Lumen Print & Pack Co.", "Granite Peak Hardware Corp", "Saffron Kitchen Supplies Ltd"]
CUSTOMERS = ["Alder Creek Holdings", "Bright Path Schools", "Cascade Dental Clinic", "Dune Valley Hotel", "Everline Pharmacy", "Fairwind Cafe",
             "Greenfield Clinic Ltd", "Harbor Light Bakery", "Ironwood Studios", "Juniper Retail Group"]
STREETS = ["14 Mill Road", "220 Station Avenue", "9 Canal Street", "77 Hillcrest Lane", "5 Foundry Way"]
CITIES = ["Dhaka 1212", "Manchester M1 4AB", "Rotterdam 3011", "Austin TX 78701", "Chattogram 4000"]
SHORT_ITEMS = ["USB-C charging cable", "Thermal paper rolls", "Ceramic floor tiles", "Packing tape 48mm", "Safety gloves (pair)", "Toner cartridge black",
               "Steel shelving unit", "LED panel light 40W", "Cotton fabric per metre", "Rice bran oil 5L", "Copper wire 2.5mm", "Whiteboard markers"]
LONG_ITEMS = ["Annual maintenance contract for air conditioning units including quarterly inspection visits and replacement of filters",
              "Industrial grade stainless steel kitchen preparation table with undershelf and adjustable feet, 180cm",
              "Professional consulting services: process review, stakeholder workshops and written recommendations report",
              "Corrugated shipping cartons, double wall, printed two colour logo, flat packed, minimum order bundle",
              "Network cabling installation per floor, including patch panels, labelling and certification testing"]


# --------------------------------------------------------------------------- ground-truth model
@dataclass
class Item:
    description: str
    quantity: Decimal
    unit_price: Decimal
    amount: Decimal
    code: str | None = None
    disc_pct: Decimal | None = None
    tax_pct: Decimal | None = None


@dataclass
class Inv:
    number: str | None
    date: date | None
    supplier: str
    customer: str | None
    currency: str | None
    items: list[Item]
    subtotal: Decimal | None
    tax: Decimal | None
    total: Decimal
    kind: str = "invoice"  # invoice | credit_note
    tax_rate: Decimal = Decimal("0")
    pages: tuple[int, int] = (1, 1)

    def truth(self) -> dict:
        return {
            "page_start": self.pages[0], "page_end": self.pages[1], "kind": self.kind,
            "fields": {
                "invoice_number": self.number, "invoice_date": self.date.isoformat() if self.date else None,
                "supplier_name": self.supplier, "customer_name": self.customer,
                "subtotal": str(self.subtotal) if self.subtotal is not None else None,
                "tax": str(self.tax) if self.tax is not None else None, "total": str(self.total), "currency": self.currency,
            },
            "line_items": [{"description": i.description, "quantity": str(i.quantity), "unit_price": str(i.unit_price), "amount": str(i.amount)} for i in self.items],
        }


@dataclass
class Style:
    name: str
    columns: list[tuple[str, str]]  # (key, header label) left to right
    header: str = "stacked"  # stacked | two_col
    rules: bool = True
    zebra: bool = False
    valign: str = "top"  # top | middle
    long_desc: bool = False
    number_label: str = "Invoice No:"
    date_label: str = "Date:"
    supplier_label: str | None = None  # e.g. "From:" / "Vendor:"; None = plain company name at the top
    customer_label: str = "Bill To:"
    sub_label: str = "Subtotal"
    tax_label: str = "Tax"
    total_label: str = "Total"
    money: str = "us"  # us | eu | plain
    date_fmt: str = "iso"  # iso | dmy_slash | dmy_dot | long | mon
    currency: str = "USD"
    currency_style: str = "code_after"  # symbol_before | code_after | code_before | symbol_after
    tax_rate: Decimal = Decimal("0.10")
    split_label: bool = False  # draw label and value as separate text objects
    repeat_header: bool = True
    footer: bool = True
    font_size: float = 9.5
    title: str = "INVOICE"
    credit_title: str = "CREDIT NOTE"
    heldout: bool = False


SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£", "BDT": "Tk "}  # DejaVu Sans has no glyph for the taka sign, and invoices in Bangladesh often write "Tk"

DEV_STYLES: list[Style] = [
    Style("classic", [("description", "Description"), ("quantity", "Qty"), ("unit_price", "Unit Price"), ("amount", "Amount")]),
    Style("item_rate", [("description", "Item"), ("unit_price", "Rate"), ("quantity", "Quantity"), ("amount", "Line Total")], rules=False,
          number_label="Invoice Number:", sub_label="Net Total", tax_label="GST", total_label="Grand Total", currency="GBP", currency_style="symbol_before", date_fmt="long"),
    Style("wrapped_top", [("description", "Description of Goods"), ("quantity", "Qty"), ("unit_price", "Price"), ("amount", "Amount")], rules=False, long_desc=True,
          number_label="Inv No.", total_label="Total Due", date_fmt="dmy_slash", split_label=True),
    Style("wrapped_middle", [("description", "Description"), ("quantity", "Qty"), ("unit_price", "Unit Price"), ("amount", "Total")], long_desc=True, valign="middle",
          zebra=True, supplier_label="From:", customer_label="Customer:", date_fmt="mon", total_label="Total Amount"),
    Style("extra_cols", [("line_no", "#"), ("code", "Code"), ("description", "Description"), ("quantity", "Qty"), ("unit_price", "Unit Price"),
                         ("disc_pct", "Disc %"), ("amount", "Amount")], number_label="Invoice #:", customer_label="Billed to:", date_fmt="dmy_dot"),
    Style("euro", [("line_no", "Pos"), ("description", "Description"), ("quantity", "Quantity"), ("unit_price", "Price"), ("amount", "Amount")],
          money="eu", currency="EUR", currency_style="symbol_after", number_label="Invoice Number:", customer_label="Customer:", date_fmt="dmy_dot", tax_label="VAT 19%",
          tax_rate=Decimal("0.19"), sub_label="Subtotal", long_desc=True),
    Style("bd_vat", [("line_no", "SL"), ("description", "Particulars"), ("quantity", "Qty"), ("unit_price", "Rate"), ("amount", "Amount")], currency="BDT",
          currency_style="symbol_before", supplier_label="Vendor:", number_label="Invoice #", customer_label="Bill To:", tax_label="VAT (15%)", tax_rate=Decimal("0.15"),
          date_fmt="dmy_slash", total_label="Total Payable", split_label=True),
    Style("two_col", [("description", "Description"), ("quantity", "Qty"), ("unit_price", "Unit Price"), ("amount", "Amount")], header="two_col", rules=False,
          number_label="Inv No.", sub_label="Net Total", tax_label="Tax", total_label="Amount Due", date_fmt="mon", repeat_header=False, long_desc=True),
]

HELDOUT_STYLES: list[Style] = []  # filled in by heldout_styles.py AFTER the extractor was frozen (see README)


# --------------------------------------------------------------------------- value formatting
def q2(d: Decimal) -> Decimal:
    return d.quantize(CENT, rounding=ROUND_HALF_UP)


def fmt_num(d: Decimal, kind: str, decimals: int = 2) -> str:
    neg = d < 0
    body = f"{abs(d):,.{decimals}f}" if kind in ("us", "eu") else f"{abs(d):.{decimals}f}"
    if kind == "eu":
        body = body.replace(",", "§").replace(".", ",").replace("§", ".")
    return ("-" if neg else "") + body


def fmt_money(d: Decimal, st: Style, with_currency: bool, currency: str | None) -> str:
    num = fmt_num(d, st.money)
    if not with_currency or currency is None:
        return num
    sym = SYMBOLS.get(currency, currency)
    neg = num.startswith("-")
    core = num.lstrip("-")
    if st.currency_style == "symbol_before":
        return f"{sym}{num}" if sym.strip().isalpha() else f"{'-' if neg else ''}{sym}{core}"  # "Tk -1,200.00" but "-$1,200.00"
    if st.currency_style == "symbol_after":
        return f"{num} {sym}"
    if st.currency_style == "code_before":
        return f"{currency} {num}"
    return f"{num} {currency}"


def fmt_qty(d: Decimal) -> str:
    return str(int(d)) if d == int(d) else f"{d:.1f}"


def fmt_date(d: date, kind: str) -> str:
    if kind == "dmy_slash":
        return d.strftime("%d/%m/%Y")
    if kind == "dmy_dot":
        return d.strftime("%d.%m.%Y")
    if kind == "long":
        return f"{d.day} {d.strftime('%B %Y')}"
    if kind == "mon":
        return d.strftime("%d-%b-%Y")
    return d.isoformat()


# --------------------------------------------------------------------------- invoice synthesis
def make_invoice(rng: random.Random, st: Style, *, n_items: int, drop: set[str] = frozenset(), kind: str = "invoice", serial: int = 0) -> Inv:
    items: list[Item] = []
    for k in range(n_items):
        if st.long_desc and rng.random() < 0.7:
            desc = rng.choice(LONG_ITEMS)
        else:
            desc = rng.choice(SHORT_ITEMS) + (f" model {rng.randint(100, 999)}" if rng.random() < 0.4 else "")
        qty = Decimal(rng.choice([1, 2, 3, 5, 10, 12, 25, 40])) if rng.random() < 0.8 else Decimal(rng.randint(1, 9)) / 2 + 1
        unit = Decimal(rng.randint(250, 480000)) / 100
        disc = Decimal(rng.choice([5, 10, 15])) if any(c[0] == "disc_pct" for c in st.columns) and rng.random() < 0.5 else None
        amount = q2(qty * unit * (1 - (disc or Decimal(0)) / 100))
        code = f"{rng.choice('ABCDEFGH')}{rng.randint(1000, 9999)}"
        items.append(Item(desc, qty, unit, amount, code, disc))
    sign = Decimal(-1) if kind == "credit_note" else Decimal(1)
    if sign < 0:
        for i in items:
            i.unit_price, i.amount = -i.unit_price, -i.amount
    subtotal = q2(sum((i.amount for i in items), Decimal(0)))
    tax = None if "tax" in drop else q2(subtotal * st.tax_rate)
    total = subtotal + (tax or Decimal(0))
    prefix = "CN" if kind == "credit_note" else rng.choice(["INV", "BN", "SI", "A"])
    number = None if "number" in drop else f"{prefix}-{rng.randint(2024, 2026)}-{rng.randint(100, 99999)}"
    d = None if "date" in drop else date(2026, 1, 1) + timedelta(days=rng.randint(0, 330))
    if d is not None and st.date_fmt in ("dmy_slash", "dmy_dot") and d.day <= 12:
        d = d.replace(day=d.day + 13)  # keep numeric dates unambiguous (DD/MM vs MM/DD is a configuration matter, not tested here)
    return Inv(
        number=number, date=d, supplier=rng.choice(SUPPLIERS), customer=None if "customer" in drop else rng.choice(CUSTOMERS),
        currency=None if "currency" in drop else st.currency, items=items, subtotal=None if "subtotal" in drop else subtotal, tax=tax, total=total,
        kind=kind, tax_rate=st.tax_rate,
    )


# --------------------------------------------------------------------------- drawing
class Pen:
    def __init__(self, doc: pymupdf.Document, size: float):
        self.doc, self.size = doc, size
        self.font = pymupdf.Font(fontfile=FONT)
        self.bold = pymupdf.Font(fontfile=FONT_BOLD)
        self.page: pymupdf.Page | None = None

    def new_page(self) -> pymupdf.Page:
        self.page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
        self.page.insert_font("F0", FONT)
        self.page.insert_font("F1", FONT_BOLD)
        return self.page

    def width(self, s: str, size: float | None = None, bold: bool = False) -> float:
        return (self.bold if bold else self.font).text_length(s, size or self.size)

    def text(self, x: float, y: float, s: str, *, size: float | None = None, bold: bool = False, align: str = "l") -> None:
        size = size or self.size
        w = self.width(s, size, bold)
        x = x - w if align == "r" else x - w / 2 if align == "c" else x
        self.page.insert_text((x, y), s, fontname="F1" if bold else "F0", fontsize=size)

    def wrap(self, s: str, max_w: float) -> list[str]:
        out, cur = [], ""
        for word in s.split():
            trial = (cur + " " + word).strip()
            if self.width(trial) <= max_w or not cur:
                cur = trial
            else:
                out.append(cur)
                cur = word
        return out + ([cur] if cur else [])


def column_geometry(st: Style) -> dict[str, tuple[float, float, str]]:
    """key -> (x_left, x_right, align). Description takes the leftover width."""
    widths = {"line_no": 26, "code": 52, "quantity": 46, "unit_price": 78, "disc_pct": 50, "tax_pct": 46, "amount": 86}
    fixed = sum(widths[k] for k, _ in st.columns if k != "description")
    desc_w = (PAGE_W - 2 * MARGIN) - fixed
    geo, x = {}, float(MARGIN)
    for key, _ in st.columns:
        w = desc_w if key == "description" else widths[key]
        geo[key] = (x, x + w, "l" if key in ("description", "code", "line_no") else "r")
        x += w
    return geo


def draw_header_block(pen: Pen, st: Style, inv: Inv) -> float:
    title = st.credit_title if inv.kind == "credit_note" else st.title
    y = 60.0
    num = inv.number
    dt = fmt_date(inv.date, st.date_fmt) if inv.date else None
    street, city = STREETS[len(inv.supplier) % 5], CITIES[len(inv.supplier) % 5]

    def pair(x_label: float, x_val: float, yy: float, label: str, value: str) -> None:
        if st.split_label:
            pen.text(x_label, yy, label)
            pen.text(x_val, yy, value)
        else:
            pen.text(x_label, yy, f"{label} {value}")

    sup = f"{st.supplier_label} {inv.supplier}" if st.supplier_label else inv.supplier
    if st.header == "two_col":
        pen.text(MARGIN, y, sup, size=13, bold=not st.supplier_label)
        pen.text(MARGIN, y + 15, street, size=9)
        pen.text(MARGIN, y + 27, city, size=9)
        pen.text(PAGE_W - MARGIN, y, title, size=16, bold=True, align="r")
        yy = y + 22
        if num:
            pair(360, 440, yy, st.number_label, num)
            yy += 14
        if dt:
            pair(360, 440, yy, st.date_label, dt)
            yy += 14
        y = max(y + 52, yy + 6)
        if inv.customer:
            pen.text(MARGIN, y, st.customer_label, bold=True)
            pen.text(MARGIN, y + 13, inv.customer)
            y += 28
        return y + 12
    pen.text(MARGIN, y, sup, size=14, bold=not st.supplier_label)
    pen.text(MARGIN, y + 15, f"{street}, {city}", size=9)
    pen.text(PAGE_W - MARGIN, y + 2, title, size=18, bold=True, align="r")
    y += 48
    if num:
        pair(MARGIN, MARGIN + pen.width(st.number_label + " ") + 4, y, st.number_label, num)
        y += 14
    if dt:
        pair(MARGIN, MARGIN + pen.width(st.date_label + " ") + 4, y, st.date_label, dt)
        y += 14
    if inv.customer:
        if st.split_label:
            pen.text(MARGIN, y, st.customer_label)
            pen.text(MARGIN + pen.width(st.customer_label + " ") + 4, y, inv.customer)
        else:
            pen.text(MARGIN, y, f"{st.customer_label} {inv.customer}")
        y += 14
    return y + 14


def draw_table_header(pen: Pen, st: Style, geo, y: float) -> float:
    page = pen.page
    if st.rules:
        page.draw_rect(pymupdf.Rect(MARGIN, y - 11, PAGE_W - MARGIN, y + 5), color=(0, 0, 0), fill=(0.9, 0.9, 0.9), width=0.6)
    for key, label in st.columns:
        x0, x1, al = geo[key]
        pen.text(x0 + 2 if al == "l" else x1 - 2, y, label, bold=True, align=al)
    return y + 18


def draw_item(pen: Pen, st: Style, geo, y: float, item: Item, idx: int, inv: Inv, zebra: bool) -> float:
    d_x0, d_x1, _ = geo["description"]
    lines = pen.wrap(item.description, d_x1 - d_x0 - 8)
    lh = st.font_size * 1.35
    height = len(lines) * lh + 6
    page = pen.page
    if zebra:
        page.draw_rect(pymupdf.Rect(MARGIN, y - lh + 2, PAGE_W - MARGIN, y - lh + 2 + height), fill=(0.96, 0.96, 0.98), color=None)
    for n, ln in enumerate(lines):
        pen.text(d_x0 + 2, y + n * lh, ln)
    y_num = y + ((len(lines) - 1) * lh / 2 if st.valign == "middle" else 0)
    values = {
        "line_no": str(idx), "code": item.code or "", "quantity": fmt_qty(item.quantity), "unit_price": fmt_num(item.unit_price, st.money),
        "disc_pct": f"{item.disc_pct:.0f}%" if item.disc_pct else "-", "amount": fmt_num(item.amount, st.money),
    }
    for key, _ in st.columns:
        if key == "description":
            continue
        x0, x1, al = geo[key]
        pen.text(x0 + 2 if al == "l" else x1 - 2, y_num, values[key], align=al)
    if st.rules:
        page.draw_line((MARGIN, y - lh + 2 + height), (PAGE_W - MARGIN, y - lh + 2 + height), color=(0.6, 0.6, 0.6), width=0.4)
    return y + height


def draw_totals(pen: Pen, st: Style, inv: Inv, y: float) -> float:
    x_label, x_val = PAGE_W - MARGIN - 190, PAGE_W - MARGIN - 2
    rows = []
    cur = inv.currency
    if inv.subtotal is not None:
        rows.append((st.sub_label, fmt_money(inv.subtotal, st, False, cur)))
    if inv.tax is not None:
        rows.append((st.tax_label, fmt_money(inv.tax, st, False, cur)))
    rows.append((st.total_label, fmt_money(inv.total, st, True, cur)))
    for k, (label, value) in enumerate(rows):
        bold = k == len(rows) - 1
        pen.text(x_label, y, label, bold=bold)
        pen.text(x_val, y, value, bold=bold, align="r")
        y += 15
    return y


def render_invoice(pen: Pen, st: Style, inv: Inv, first_page_index: int) -> int:
    """Draw one invoice (possibly over several pages). Returns the number of pages used."""
    geo = column_geometry(st)
    pen.size = st.font_size
    pen.new_page()
    y = draw_header_block(pen, st, inv)
    y = draw_table_header(pen, st, geo, y)
    pages = 1
    lh = st.font_size * 1.35
    for idx, item in enumerate(inv.items, start=1):
        need = len(pen.wrap(item.description, geo["description"][1] - geo["description"][0] - 8)) * lh + 8
        if y + need > 720:
            pen.new_page()
            pages += 1
            y = 70.0
            if st.repeat_header:
                y = draw_table_header(pen, st, geo, y)
        y = draw_item(pen, st, geo, y, item, idx, inv, st.zebra and idx % 2 == 0)
    if y + 60 > 780:
        pen.new_page()
        pages += 1
        y = 70.0
    draw_totals(pen, st, inv, y + 10)
    return pages


def footers(pen: Pen, st: Style, first_page: int, n_pages: int) -> None:
    if not st.footer:
        return
    for k in range(n_pages):
        page = pen.doc[first_page + k]
        page.insert_font("F0", FONT)
        page.insert_text((PAGE_W / 2 - 25, 815), f"Page {k + 1} of {n_pages}", fontname="F0", fontsize=8)


# --------------------------------------------------------------------------- scans
DEGRADATIONS = {
    "scan_clean": {}, "scan_noise": {"noise": 22}, "scan_blur": {"blur": 1.3}, "scan_rotate": {"rot": 2.5}, "scan_lowres": {"dpi": 110},
    "scan_combined": {"noise": 14, "blur": 0.9, "rot": -1.5, "contrast": 0.75},
}


def rasterise(pdf_path: Path, out_path: Path, kind: str, seed: int) -> None:
    """Re-render each page to an image, degrade it, and save an image-only PDF (no text layer), like a scanner."""
    params = DEGRADATIONS[kind]
    src = pymupdf.open(pdf_path)
    out = pymupdf.open()
    rng = np.random.RandomState(seed)
    for page in src:
        pix = page.get_pixmap(dpi=params.get("dpi", 200), colorspace=pymupdf.csGRAY, alpha=False)
        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.stride)[:, : pix.width].astype(np.float32)
        if "contrast" in params:
            arr = 128 + (arr - 128) * params["contrast"]
        if "blur" in params:
            arr = cv2.GaussianBlur(arr, (0, 0), params["blur"])
        if "noise" in params:
            arr = arr + rng.normal(0, params["noise"], arr.shape)
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        if "rot" in params:
            img = img.rotate(params["rot"], resample=Image.BICUBIC, fillcolor=255)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        new = out.new_page(width=PAGE_W, height=PAGE_H)
        new.insert_image(new.rect, stream=buf.getvalue())
    out.save(str(out_path), deflate=True)
    out.close()
    src.close()


# --------------------------------------------------------------------------- corpus
@dataclass
class DocSpec:
    file: str
    style: str
    condition: str
    note: str
    invoices: list[dict] = field(default_factory=list)
    pages: int = 0
    heldout: bool = False


def build_corpus(out_dir: Path, *, seed: int = 20261202, styles: list[Style] | None = None, per_style: int = 3, scans_per_style: int = 1,
                 scan_kinds: tuple[str, ...] = ("scan_clean", "scan_noise", "scan_rotate", "scan_combined")) -> list[DocSpec]:
    """Write PDFs + ground truth to out_dir/<name>.pdf and out_dir/truth.json. Returns the specs."""
    styles = styles if styles is not None else DEV_STYLES + HELDOUT_STYLES
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    specs: list[DocSpec] = []

    def write(name: str, style: Style, invs: list[Inv], condition: str, note: str, scan: str | None = None) -> None:
        doc = pymupdf.open()
        pen = Pen(doc, style.font_size)
        page_no = 0
        for inv in invs:
            used = render_invoice(pen, style, inv, page_no)
            inv.pages = (page_no + 1, page_no + used)
            footers(pen, style, page_no, used)
            page_no += used
        path = out_dir / f"{name}.pdf"
        doc.save(str(path), deflate=True)
        doc.close()
        if scan:
            digital = path
            path = out_dir / f"{name}__{scan}.pdf"
            rasterise(digital, path, scan, rng.randint(0, 10_000))
            digital.unlink()
            condition = scan
        specs.append(DocSpec(path.name, style.name, condition, note, [i.truth() for i in invs], page_no, style.heldout))

    for st in styles:
        for k in range(per_style):
            write(f"{st.name}_single_{k}", st, [make_invoice(rng, st, n_items=rng.randint(3, 7))], "digital", "single invoice")
        write(f"{st.name}_credit", st, [make_invoice(rng, st, n_items=3, kind="credit_note")], "digital", "credit note, negative amounts")
        for drop in ({"tax"}, {"customer", "date"}, {"currency", "subtotal"}):
            write(f"{st.name}_missing_{'_'.join(sorted(drop))}", st, [make_invoice(rng, st, n_items=4, drop=set(drop))], "digital", f"missing: {', '.join(sorted(drop))}")
        write(f"{st.name}_multi3", st, [make_invoice(rng, st, n_items=rng.randint(2, 5)) for _ in range(3)], "digital", "three invoices in one PDF")
        write(f"{st.name}_longtable", st, [make_invoice(rng, st, n_items=34)], "digital", f"34 line items over several pages (header repeated: {st.repeat_header})")
        for k in range(scans_per_style):
            for kind in scan_kinds:
                write(f"{st.name}_scan{k}", st, [make_invoice(rng, st, n_items=rng.randint(3, 6))], "digital", "scanned single invoice", scan=kind)
    (out_dir / "truth.json").write_text(json.dumps([s.__dict__ for s in specs], indent=1), encoding="utf-8")
    return specs


if __name__ == "__main__":
    import sys

    target = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/independent-corpus")
    made = build_corpus(target)
    print(f"{len(made)} documents written to {target}")
