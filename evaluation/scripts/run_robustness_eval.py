"""Robustness / success-and-failure-rate evaluation against the REAL running API (synthetic files).

The labelled extraction corpora contain only well-formed documents, so their 100 % success rate says nothing about bad input.
This script sends a fixed set of well-formed controls and deliberately bad files, then records what the system really did.

    cd backend && API_KEY=... python ../evaluation/scripts/run_robustness_eval.py --api http://127.0.0.1:8000 \
        --out ../evaluation/reports/final_robustness_eval

Outcome classes: processed (done/needs_review), failed (accepted, then failed cleanly with a readable reason),
rejected (refused at upload with a reason). "Handled" = the outcome is one the design allows for that file. A file is NOT handled
if the API errored (5xx), the document stayed stuck, or a bad file was processed as if it were fine.
"""
import argparse
import io
import json
import os
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from tests import synthetic as syn  # noqa: E402

import seed_demo_data  # noqa: E402


def build(tmp: Path) -> list[tuple[str, bytes, set[str], str]]:
    """(filename, bytes, allowed outcomes, description)"""
    good_pdfs = dict(seed_demo_data.build())
    P = {"processed"}
    cases: list[tuple[str, bytes, set[str], str]] = []

    def add(name, data, allowed, desc):
        cases.append((name, data if isinstance(data, bytes) else data.read_bytes(), allowed, desc))

    # --- well-formed controls
    add("ok_digital_invoice.pdf", good_pdfs["acme-invoice-2026-001.pdf"], P, "control: digital PDF invoice")
    add("ok_two_invoices.pdf", good_pdfs["two-invoices-april.pdf"], P, "control: one PDF with two invoices")
    add("ok_register.xlsx", good_pdfs["acme-march-register.xlsx"], P, "control: Excel register")
    syn.make_csv(tmp / "ok.csv"); add("ok_table.csv", tmp / "ok.csv", P, "control: CSV")
    syn.make_xls(tmp / "ok.xls"); add("ok_legacy.xls", tmp / "ok.xls", P, "control: legacy .xls, several sheets")
    syn.make_image(tmp / "ok.png", 1, "clean"); add("ok_scan_clean.png", tmp / "ok.png", P, "control: clean scan, OCR")
    syn.make_image(tmp / "noisy.jpg", 2, "noise"); add("ok_scan_noisy.jpg", tmp / "noisy.jpg", P, "control: noisy JPEG scan, OCR")
    syn.make_multipage_tiff(tmp / "ok.tiff", 3, 5); add("ok_multipage.tiff", tmp / "ok.tiff", P, "control: 3-page TIFF, OCR")
    syn.make_scanned_pdf(tmp / "scan.pdf", 2, 7, "combined"); add("ok_scanned.pdf", tmp / "scan.pdf", P, "control: scanned PDF, low quality")
    syn.make_image(tmp / "up.png", 3, "clean"); syn.make_upside_down_png(tmp / "up.png", 3); add("ok_upside_down.png", tmp / "up.png", P, "control: upside-down scan")
    # --- bad or hostile input
    syn.garbage_pdf(tmp / "g.pdf"); add("bad_garbage.pdf", tmp / "g.pdf", {"failed", "rejected"}, "PDF header followed by random bytes")
    syn.make_encrypted_pdf(tmp / "e.pdf"); add("bad_password.pdf", tmp / "e.pdf", {"failed", "rejected"}, "password-protected PDF")
    add("bad_zero_pages.pdf", syn.ZERO_PAGE_PDF, {"failed", "rejected"}, "PDF with no pages")
    syn.bad_png(tmp / "b.png"); add("bad_corrupt.png", tmp / "b.png", {"failed", "rejected"}, "PNG header + junk")
    syn.make_xlsx(tmp / "x.xlsx"); syn.truncated_xlsx(tmp / "t.xlsx", tmp / "x.xlsx"); add("bad_truncated.xlsx", tmp / "t.xlsx", {"rejected", "failed"}, "half of a valid workbook")
    syn.bad_xls(tmp / "b.xls"); add("bad_corrupt.xls", tmp / "b.xls", {"rejected", "failed"}, "OLE header + zeros")
    add("bad_empty.pdf", b"", {"rejected"}, "zero-byte file")
    add("bad_disguised.pdf", b"MZ\x90\x00" + b"\x00" * 500, {"rejected"}, "Windows executable named .pdf")
    add("bad_unsupported.txt", b"plain text, not a supported type", {"rejected"}, "unsupported extension")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:  # a real zip bomb shape: 300 MB of zeros in a few hundred KB
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("xl/workbook.xml", '<?xml version="1.0"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>')
        with z.open("xl/worksheets/sheet1.xml", "w", force_zip64=True) as m:
            chunk = b"0" * (1024 * 1024)
            for _ in range(300):
                m.write(chunk)
    add("bad_zipbomb.xlsx", buf.getvalue(), {"rejected"}, f"zip bomb: {len(buf.getvalue()) // 1024} KB that unpacks to 300 MB")
    syn.make_blank_pdf(tmp / "blank.pdf", 2); add("edge_blank_pages.pdf", tmp / "blank.pdf", {"needs_review"}, "two blank pages: no text, not an error")
    add("edge_empty_table.csv", b"Invoice No,Supplier,Total\n", {"needs_review", "processed"}, "CSV with a header and no rows")
    return cases


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    ap.add_argument("--out", required=True)
    ap.add_argument("--wait", type=int, default=300)
    a = ap.parse_args()
    key = os.environ.get("API_KEY") or sys.exit("Set API_KEY")
    with tempfile.TemporaryDirectory() as td, httpx.Client(base_url=a.api, headers={"X-API-Key": key}, timeout=120) as c:
        cases = build(Path(td))
        t0 = time.time()
        rows = []
        for start in range(0, len(cases), 10):  # <= 10 files per request
            batch = cases[start:start + 10]
            r = c.post("/api/v1/documents", files=[("files", (n, d, "application/octet-stream")) for n, d, _, _ in batch])
            results = {x["filename"]: x for x in r.json()["results"]} if r.status_code < 500 else {}
            for n, d, allowed, desc in batch:
                x = results.get(n, {"status": "api_error", "error": f"HTTP {r.status_code}"})
                rows.append({"file": n, "description": desc, "bytes": len(d), "allowed": sorted(allowed), "upload": x["status"], "document_id": x.get("document_id"),
                             "reason": x.get("error"), "final": None, "error_message": None, "http": r.status_code})
        deadline = time.time() + a.wait
        while time.time() < deadline:
            pending = 0
            for row in rows:
                if row["document_id"] and row["final"] is None:
                    resp = c.get(f"/api/v1/documents/{row['document_id']}/status")
                    if resp.status_code == 429:  # the API's own rate limiter (300/min): wait as told
                        time.sleep(float(resp.headers.get("Retry-After", "5")))
                        pending += 1
                        continue
                    st = resp.json()
                    if st["status"] in ("queued", "processing"):
                        pending += 1
                    else:
                        row["final"], row["error_message"] = st["status"], st.get("error_message")
            if not pending:
                break
            time.sleep(2)
        total = time.time() - t0
    for row in rows:
        if row["upload"] == "rejected":
            row["outcome"] = "rejected"
        elif row["upload"] == "duplicate":
            row["outcome"] = "duplicate"
        elif row["final"] == "failed":
            row["outcome"] = "failed"
        elif row["final"] in ("done", "needs_review", "completed"):
            row["outcome"] = "needs_review" if row["final"] == "needs_review" else "processed"
        else:
            row["outcome"] = "stuck_or_error"
        ok_set = set(row["allowed"]) | ({"needs_review"} if "processed" in row["allowed"] else set())
        row["handled"] = row["outcome"] in ok_set
    controls = [r for r in rows if r["file"].startswith("ok_")]
    bad = [r for r in rows if r["file"].startswith(("bad_", "edge_"))]
    summary = {
        "files": len(rows), "seconds": round(total, 1),
        "controls": len(controls), "controls_processed": sum(r["outcome"] in ("processed", "needs_review") for r in controls),
        "bad_inputs": len(bad), "bad_handled_as_designed": sum(r["handled"] for r in bad),
        "bad_rejected_at_upload": sum(r["outcome"] == "rejected" for r in bad), "bad_failed_cleanly_with_reason": sum(r["outcome"] == "failed" and bool(r["error_message"]) for r in bad),
        "unhandled": [r["file"] for r in rows if not r["handled"]],
        "api_5xx": sum(r["http"] >= 500 for r in rows), "stuck": sum(r["outcome"] == "stuck_or_error" for r in rows),
    }
    Path(a.out + ".json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=2, default=str))
    md = ["# Robustness evaluation (success and failure rate on good and bad input)", "",
          "**SYNTHETIC files** sent to the real API of a running stack (PostgreSQL, Redis, worker, Tesseract). The controls are well-formed; the rest are deliberately broken or hostile. This is not a rate on real-world traffic.", "",
          f"* Controls processed without failure: **{summary['controls_processed']} / {summary['controls']}**",
          f"* Bad or edge inputs handled as designed: **{summary['bad_handled_as_designed']} / {summary['bad_inputs']}** ({summary['bad_rejected_at_upload']} refused at upload, {summary['bad_failed_cleanly_with_reason']} failed cleanly with a reason)",
          f"* API 5xx errors: {summary['api_5xx']}; documents stuck: {summary['stuck']}; unhandled: {summary['unhandled'] or 'none'}",
          f"* Wall time for all {summary['files']} files (upload + processing): {summary['seconds']} s", "",
          "| File | What it is | Result | Allowed | Reason / message |", "|---|---|---|---|---|"]
    for r in rows:
        msg = (r["reason"] or r["error_message"] or "").replace("|", "/")[:110]
        md.append(f"| {r['file']} | {r['description']} | **{r['outcome']}** {'ok' if r['handled'] else 'NOT HANDLED'} | {', '.join(r['allowed'])} | {msg} |")
    Path(a.out + ".md").write_text("\n".join(md) + "\n")
    print(json.dumps(summary, indent=1))
    return 0 if not summary["unhandled"] and not summary["api_5xx"] else 1


if __name__ == "__main__":
    sys.exit(main())
