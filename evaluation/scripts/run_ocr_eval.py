"""Measured evaluation of document text extraction on SYNTHETIC documents with known ground truth.

Run from the backend directory (so the app and test generators are importable):

    cd backend && python ../evaluation/scripts/run_ocr_eval.py --tag py313 --pages 5

Every number in the report is produced by this script on the machine that ran it. Nothing is
copied from elsewhere. Engines that cannot run are reported as "not run" with the reason.
"""

import argparse
import json
import os
import platform
import re
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://unused/unused")
os.environ.setdefault("API_KEY", "evaluation-only-key-0123456789")

from rapidfuzz.distance import Levenshtein  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.services.extractors.factory import open_extractor  # noqa: E402
from app.services.ocr.runner import build_ocr_runner  # noqa: E402
from tests import synthetic as syn  # noqa: E402

QUALITIES = list(syn.DEGRADATIONS)


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def cer(truth: str, got: str) -> float:
    t, g = norm(truth), norm(got)
    return Levenshtein.distance(t, g) / max(len(t), 1)


def wer(truth: str, got: str) -> float:
    t, g = norm(truth).split(" "), norm(got).split(" ")
    return Levenshtein.distance(t, g) / max(len(t), 1)


def summarize(rows: list[dict]) -> dict:
    """rows: per-page dicts with cer, wer, exact, ms, conf."""
    ms = [r["ms"] for r in rows]
    confs = [r["conf"] for r in rows if r["conf"] is not None]
    return {
        "pages": len(rows),
        "cer_mean": round(statistics.mean(r["cer"] for r in rows), 4),
        "wer_mean": round(statistics.mean(r["wer"] for r in rows), 4),
        "exact_page_match_rate": round(sum(r["exact"] for r in rows) / len(rows), 3),
        "ms_per_page_mean": round(statistics.mean(ms)),
        "ms_per_page_median": round(statistics.median(ms)),
        "ocr_confidence_mean": round(statistics.mean(confs), 3) if confs else None,
        "failed_pages": sum(r["failed"] for r in rows),
    }


def score_pages(path: Path, file_type: str, truths: list[str], settings: Settings) -> list[dict]:
    extractor = open_extractor(str(path), file_type, settings, build_ocr_runner(settings) if file_type in ("pdf", "png", "jpg", "tiff") else None)
    rows = []
    try:
        results = list(extractor.pages(set()))
    finally:
        extractor.close()
    for result, truth in zip(results, truths):
        rows.append({
            "cer": cer(truth, result.content), "wer": wer(truth, result.content),
            "exact": norm(truth) == norm(result.content), "ms": result.duration_ms or 0,
            "conf": result.confidence, "failed": bool(result.error), "method": result.method,
        })
    return rows


def make_settings(engine: str, preprocess: bool = True) -> Settings:
    return Settings(_env_file=None, database_url="postgresql+psycopg://x/x", api_key="evaluation-only-key-0123456789",
                    ocr_engine=engine, ocr_preprocess=preprocess)


# ----------------------------------------------------------------------------- spreadsheets / CSV
def expected_cells(rows: list[list]) -> dict[int, list[str]]:
    from datetime import date

    out = {}
    for n, row in enumerate(rows, start=1):
        cells = ["" if v is None else (v.isoformat() if isinstance(v, date) else (f"{v:.12g}" if isinstance(v, float) else str(v))) for v in row]
        while cells and not cells[-1]:
            cells.pop()
        if cells:
            out[n] = cells
    return out


def parse_sheet_text(pages) -> dict[str, dict[int, list[str]]]:
    parsed: dict[str, dict[int, list[str]]] = {}
    for p in pages:
        sheet = parsed.setdefault(p.sheet_name or "", {})
        for line in p.content.splitlines():
            m = re.match(r"\[row (\d+)\] (.*)$", line)
            if m:
                sheet[int(m.group(1))] = m.group(2).split(" | ")
    return parsed


def score_tabular(path: Path, file_type: str, ground: dict[str, list[list]], settings: Settings) -> dict:
    t0 = time.perf_counter()
    extractor = open_extractor(str(path), file_type, settings)
    pages = list(extractor.pages(set()))
    extractor.close()
    elapsed_ms = (time.perf_counter() - t0) * 1000
    parsed = parse_sheet_text(pages)
    total = correct = rows_total = rows_ok = 0
    for sheet, rows in ground.items():
        got = parsed.get(sheet, {})
        for n, cells in expected_cells(rows).items():
            rows_total += 1
            rows_ok += n in got
            for i, cell in enumerate(cells):
                total += 1
                correct += n in got and i < len(got[n]) and got[n][i] == cell
    return {"cells": total, "cells_correct": correct, "cell_accuracy": round(correct / total, 4),
            "rows": rows_total, "rows_with_correct_row_number": rows_ok, "ms_total": round(elapsed_ms, 1)}


CSV_GROUND = {"": [["Invoice No", "Supplier", "Total"], ["INV-1001", "Café Müller GmbH", "120.50"], ["INV-1002", "Acme, Inc", "99.00"], [None], ["INV-1004", "Zoë Supplies", "10.00"]]}


# ----------------------------------------------------------------------------- large documents
LARGE_CHILD = r"""
import json, os, resource, sys, time
sys.path.insert(0, sys.argv[1]); os.environ["DATABASE_URL"]="postgresql+psycopg://x/x"; os.environ["API_KEY"]="evaluation-only-key-0123456789"
from app.core.config import Settings
from app.services.extractors.factory import open_extractor
from app.services.ocr.runner import build_ocr_runner
path, ftype, engine = sys.argv[2], sys.argv[3], sys.argv[4]
s = Settings(_env_file=None, database_url="x", api_key="evaluation-only-key-0123456789", ocr_engine=engine)
base = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
ex = open_extractor(path, ftype, s, build_ocr_runner(s) if ftype == "pdf" else None)
n = chars = 0; t0 = time.perf_counter()
for r in ex.pages(set()):
    n += 1; chars += len(r.content)
ex.close()
print(json.dumps({"pages": n, "chars": chars, "seconds": round(time.perf_counter()-t0, 2),
                  "rss_before_mb": round(base/1024, 1), "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024, 1)}))
"""


def run_large(path: Path, file_type: str, engine: str) -> dict:
    out = subprocess.run([sys.executable, "-c", LARGE_CHILD, str(BACKEND), str(path), file_type, engine],
                         capture_output=True, text=True, timeout=3600)
    if out.returncode != 0:
        return {"error": out.stderr[-500:]}
    result = json.loads(out.stdout.strip().splitlines()[-1])
    result["file_mb"] = round(path.stat().st_size / 1e6, 1)
    result["pages_per_second"] = round(result["pages"] / result["seconds"], 2)
    return result


# ----------------------------------------------------------------------------- main
def engine_status(engine: str) -> tuple[bool, str]:
    settings = make_settings(engine)
    runner = build_ocr_runner(settings)
    if runner.primary.name != engine:
        reason = "engine unavailable"
        if engine == "paddle":
            from app.services.ocr.paddle_engine import PaddleEngine

            reason = PaddleEngine().is_available()[1] or reason
        return False, reason
    return runner.primary.is_available()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="local")
    ap.add_argument("--pages", type=int, default=5, help="pages per quality level / per image type")
    ap.add_argument("--engines", default="tesseract,paddle")
    ap.add_argument("--large-digital", type=int, default=1000)
    ap.add_argument("--large-scanned", type=int, default=30)
    ap.add_argument("--skip-large", action="store_true")
    args = ap.parse_args()

    work = Path(tempfile.mkdtemp(prefix="docai-eval-"))
    report: dict = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data": "SYNTHETIC documents generated by backend/tests/synthetic.py (seeded, deterministic). Not real invoices.",
        "environment": {
            "python": platform.python_version(), "platform": platform.platform(), "cpus": os.cpu_count(),
            "tesseract": subprocess.run(["tesseract", "--version"], capture_output=True, text=True).stdout.splitlines()[0],
        },
        "pages_per_group": args.pages, "engines": {}, "no_ocr_types": {},
    }
    t = Settings  # noqa: F841
    base_settings = make_settings("tesseract")

    # --- types that need no OCR (engine independent)
    truths = syn.make_digital_pdf(work / "digital.pdf", args.pages * 2, seed=100)
    report["no_ocr_types"]["digital_pdf (text layer)"] = summarize(score_pages(work / "digital.pdf", "pdf", truths, base_settings))
    syn.make_xlsx(work / "b.xlsx"); syn.make_xls(work / "b.xls")
    report["no_ocr_types"]["xlsx (3 sheets)"] = score_tabular(work / "b.xlsx", "xlsx", syn.spreadsheet_rows(), base_settings)
    report["no_ocr_types"]["xls (3 sheets)"] = score_tabular(work / "b.xls", "xls", syn.spreadsheet_rows(), base_settings)
    for enc in ("utf-8", "utf-8-sig", "utf-16", "cp1252"):
        syn.make_csv(work / f"{enc}.csv", encoding=enc)
        report["no_ocr_types"][f"csv ({enc})"] = score_tabular(work / f"{enc}.csv", "csv", CSV_GROUND, base_settings)

    # --- OCR types, per engine
    for engine in [e.strip() for e in args.engines.split(",")]:
        ok, reason = engine_status(engine)
        if not ok:
            report["engines"][engine] = {"status": "NOT RUN", "reason": reason}
            print(f"[{engine}] not run: {reason}")
            continue
        settings = make_settings(engine)
        data: dict = {"status": "run", "scanned_pdf_by_quality": {}, "images": {}, "preprocessing_ablation": {}}
        for q in QUALITIES:
            path = work / f"scan_{q}_{engine}.pdf"
            truths = syn.make_scanned_pdf(path, args.pages, seed=200, quality=q)
            data["scanned_pdf_by_quality"][q] = summarize(score_pages(path, "pdf", truths, settings))
            print(f"[{engine}] scanned_pdf {q}: {data['scanned_pdf_by_quality'][q]['cer_mean']}")
        for ext in ("png", "jpg", "tiff"):
            rows = []
            for i in range(args.pages):
                p = work / f"img_{i}.{ext}"
                truth = syn.make_image(p, seed=300 + i)
                rows += score_pages(p, ext, [truth], settings)
            data["images"][f"{ext} (clean)"] = summarize(rows)
        rows = []
        for i in range(args.pages):
            p = work / f"poor_{i}.png"
            truth = syn.make_image(p, seed=400 + i, quality="combined")
            rows += score_pages(p, "png", [truth], settings)
        data["images"]["png (combined moderate: noise+blur+skew+low contrast)"] = summarize(rows)
        # Does preprocessing help? Same images, with and without it.
        for q in ("clean", "noise_heavy", "rotate_heavy", "lowcontrast_heavy", "shadow", "combined_heavy"):
            pair = {}
            for label, pre in (("with_preprocessing", True), ("without_preprocessing", False)):
                rows = []
                for i in range(3):
                    p = work / f"abl_{q}_{i}.png"
                    truth = syn.make_image(p, seed=500 + i, quality=q)
                    rows += score_pages(p, "png", [truth], make_settings(engine, pre))
                pair[label] = summarize(rows)
            data["preprocessing_ablation"][q] = pair
        report["engines"][engine] = data

    # --- large documents (fresh process each, so peak memory is meaningful)
    if not args.skip_large:
        big = work / "large_digital.pdf"
        syn.make_digital_pdf(big, args.large_digital, seed=0)
        report["large_digital_pdf"] = run_large(big, "pdf", "tesseract")
        report["large_digital_pdf"]["requested_pages"] = args.large_digital
        scanned = work / "large_scanned.pdf"
        syn.make_scanned_pdf(scanned, args.large_scanned, seed=0)
        report["large_scanned_pdf_tesseract"] = run_large(scanned, "pdf", "tesseract")
        if report["engines"].get("paddle", {}).get("status") == "run":
            report["large_scanned_pdf_paddle"] = run_large(scanned, "pdf", "paddle")

    out_dir = Path(__file__).resolve().parents[1] / "reports"
    out_dir.mkdir(exist_ok=True)
    (out_dir / f"m3_ocr_eval_{args.tag}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    (out_dir / f"m3_ocr_eval_{args.tag}.md").write_text(render_markdown(report))
    print(f"report written to evaluation/reports/m3_ocr_eval_{args.tag}.(json|md)")


def render_markdown(r: dict) -> str:
    L = [f"# Milestone 3 extraction evaluation ({r['generated_at']})", "",
         f"Data: {r['data']}", f"Environment: Python {r['environment']['python']}, {r['environment']['tesseract']}, {r['environment']['cpus']} CPUs",
         f"{r['pages_per_group']} pages per group. CER/WER = character/word error rate after whitespace normalisation (lower is better).", ""]
    L += ["## Types without OCR", "", "| Type | Result |", "|---|---|"]
    for k, v in r["no_ocr_types"].items():
        if "cell_accuracy" in v:
            L.append(f"| {k} | cells {v['cells_correct']}/{v['cells']} correct ({v['cell_accuracy']:.1%}), rows with correct row number {v['rows_with_correct_row_number']}/{v['rows']}, {v['ms_total']} ms total |")
        else:
            L.append(f"| {k} | {v['pages']} pages, CER {v['cer_mean']}, exact page match {v['exact_page_match_rate']:.0%}, {v['ms_per_page_mean']} ms/page |")
    hdr = "| Group | Pages | CER | WER | Exact page match | ms/page (mean) | ms/page (median) | OCR confidence |\n|---|---|---|---|---|---|---|---|"
    def row(name, s):
        return f"| {name} | {s['pages']} | {s['cer_mean']} | {s['wer_mean']} | {s['exact_page_match_rate']:.0%} | {s['ms_per_page_mean']} | {s['ms_per_page_median']} | {s['ocr_confidence_mean']} |"
    for engine, d in r["engines"].items():
        L += ["", f"## OCR engine: {engine}", ""]
        if d["status"] != "run":
            L.append(f"**NOT RUN** - {d['reason']}")
            continue
        L += ["### Scanned PDF by image quality", "", hdr] + [row(q, s) for q, s in d["scanned_pdf_by_quality"].items()]
        L += ["", "### Images", "", hdr] + [row(q, s) for q, s in d["images"].items()]
        L += ["", "### Preprocessing on/off (same images, CER)", "", "| Quality | with preprocessing | without | ms/page with | ms/page without |", "|---|---|---|---|---|"]
        for q, pair in d["preprocessing_ablation"].items():
            a, b = pair["with_preprocessing"], pair["without_preprocessing"]
            L.append(f"| {q} | {a['cer_mean']} | {b['cer_mean']} | {a['ms_per_page_mean']} | {b['ms_per_page_mean']} |")
    for key in ("large_digital_pdf", "large_scanned_pdf_tesseract", "large_scanned_pdf_paddle"):
        if key in r:
            L += ["", f"## {key}", "", "```", json.dumps(r[key], indent=1), "```"]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
