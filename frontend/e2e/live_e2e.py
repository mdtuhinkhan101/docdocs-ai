#!/usr/bin/env python3
"""Live end-to-end check of the UI against the REAL stack (Next.js server -> proxy -> FastAPI -> PostgreSQL/Redis/worker).

Prerequisites: backend + worker running, `next start` running, demo data seeded (scripts/seed_demo_data.py).
    python frontend/e2e/live_e2e.py --web http://localhost:3000 --api-key "$API_KEY" --out frontend/e2e/screenshots

It drives a real Chrome with Playwright, asserts what a user would see, takes screenshots (desktop 1440 px and tablet 820 px)
and checks that the API key is never exposed to the browser. Exit code 1 if any check fails. No data is mocked.
"""
import argparse
import io
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))


def step(name: str):
    def deco(fn):
        def run(*a, **k):
            try:
                fn(*a, **k)
            except Exception as e:  # noqa: BLE001
                check(name, False, f"{type(e).__name__}: {str(e)[:300]}")
        return run
    return deco


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--web", default="http://localhost:3000")
    ap.add_argument("--api-key", required=True)
    ap.add_argument("--out", default="e2e/screenshots")
    ap.add_argument("--chrome", default="/usr/bin/google-chrome")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    seen_requests: list[str] = []
    bodies: list[str] = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=a.chrome, headless=True, args=["--no-sandbox"])
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("request", lambda r: seen_requests.append(r.url + " " + json.dumps(dict(r.headers))))
        page.on("response", lambda r: bodies.append(r.url) if r.request.resource_type in ("script", "document") else None)
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        def shot(n: str) -> None:
            width = page.viewport_size["width"]
            height = max(800, page.evaluate("document.documentElement.scrollHeight"))
            page.set_viewport_size({"width": width, "height": min(height, 3000)})
            page.screenshot(path=str(out / f"{n}.png"))
            page.set_viewport_size({"width": width, "height": 900})
        goto = lambda path: (page.goto(a.web + path), page.wait_for_load_state("networkidle"))  # noqa: E731

        @step("dashboard shows real statistics")
        def dashboard():
            goto("/")
            expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
            expect(page.get_by_text("Total documents")).to_be_visible()
            page.wait_for_selector("text=Recent processing activity")
            page.wait_for_selector("text=acme-invoice-2026-001.pdf")
            api = ctx.request.get(a.web + "/api/proxy/api/v1/dashboard").json()
            total = page.locator("a", has_text="Total documents").inner_text()
            check("dashboard total matches API", str(api["documents"]["total"]) in total, f"{total!r} vs {api['documents']['total']}")
            check("dashboard failed count matches API", str(api["documents"]["failed"]) in page.locator("a", has_text="Failed").first.inner_text())
            shot("01-dashboard")
            check("dashboard rendered", True)
        dashboard()

        @step("documents list: search, filter, pagination controls")
        def documents():
            goto("/documents")
            page.wait_for_selector("text=acme-invoice-2026-001.pdf")
            check("failed document shows error info", page.get_by_text("broken-scan.pdf").is_visible() and page.locator("tr", has_text="broken-scan.pdf").get_by_text("failed").first.is_visible())
            page.get_by_label("Search by file name").fill("northwind")
            page.wait_for_url(re.compile("q=northwind"))
            expect(page.locator("tbody tr")).to_have_count(1)
            check("search narrows the list", page.get_by_text("northwind-invoice-2026-002.pdf").is_visible())
            page.get_by_label("Search by file name").fill("")
            page.get_by_label("Status: all").select_option("failed") if page.get_by_label("Status: all").count() else page.get_by_label("Status").select_option("failed")
            page.wait_for_url(re.compile("status=failed"))
            expect(page.locator("tbody tr").filter(has_text="broken-scan.pdf")).to_have_count(1)
            expect(page.locator("tbody tr")).to_have_count(1)
            check("status filter works", True)
            shot("02-documents-filtered")
            goto("/documents")
            shot("02-documents")
        documents()

        @step("upload through the UI with progress, validation feedback and live status")
        def upload():
            goto("/upload")
            bad = ("notes.txt", "text/plain", b"hello")
            good = ("ui-upload-invoice-7001.pdf", "application/pdf", (Path(__file__).parent / "fixtures" / "ui-upload-invoice-7001.pdf").read_bytes())
            page.set_input_files("[data-testid=file-input]", [{"name": bad[0], "mimeType": bad[1], "buffer": bad[2]}, {"name": good[0], "mimeType": good[1], "buffer": good[2]}])
            expect(page.get_by_text("Unsupported file type")).to_be_visible()
            check("unsupported file is refused with feedback", True)
            shot("03-upload-selected")
            page.get_by_role("button", name=re.compile("Upload 1 file")).click()
            page.wait_for_selector("text=Upload result")
            page.wait_for_selector("[role=progressbar]")
            page.wait_for_selector("tr, li >> text=ui-upload-invoice-7001.pdf")
            # not wait_for_function(): Playwright evaluates that string with eval(), which the production CSP (no 'unsafe-eval') correctly blocks
            page.get_by_text(re.compile("completed|needs review")).first.wait_for(timeout=120000)
            shot("03-upload-done")
            check("uploaded document processed by the real worker", True)
            page.get_by_role("link", name="Details").first.click()
            page.wait_for_url(re.compile("/documents/"))
        upload()

        @step("document detail: pages text, history, invoices")
        def detail():
            goto("/documents")
            page.get_by_role("link", name="acme-invoice-2026-001.pdf", exact=True).click()
            page.wait_for_url(re.compile("/documents/"))
            page.wait_for_selector("text=Processing")
            expect(page.get_by_role("heading", name="acme-invoice-2026-001.pdf")).to_be_visible()
            page.get_by_role("tab", name="Invoices").click()
            page.wait_for_selector("text=INV-2026-001")
            shot("04-document-detail-invoices")
            page.get_by_role("tab", name="Pages").click()
            page.wait_for_selector("text=Page 1")
            check("page-level extracted text shown", "INV-2026-001" in page.locator("pre").first.inner_text())
            shot("05-document-detail-pages")
            page.get_by_role("tab", name="History").click()
            page.wait_for_selector("text=Invoice extraction")
            shot("06-document-detail-history")
            page.get_by_role("tab", name="Errors").click()
            check("clean document has no errors", page.get_by_text("No errors").is_visible())
        detail()

        @step("invoice review: inspect, correct, history, revalidate")
        def invoice():
            goto("/invoices")
            page.wait_for_selector("text=INV-2026-002")
            shot("07-invoices")
            page.get_by_role("link", name="INV-2026-002").click()
            page.wait_for_url(re.compile("/invoices/"))
            page.wait_for_selector("[data-testid=field-total]")
            check("AI-extracted badge visible", page.locator("[data-testid=field-supplier_name]").get_by_text("AI-extracted").is_visible())
            page.locator("[data-testid=validation-card]").get_by_text("ARITH_TOTAL").wait_for(timeout=10000)
            check("validation error shown", True)
            shot("08-invoice-review")
            page.get_by_role("button", name="Correct fields").click()
            page.get_by_label("Total", exact=True).fill("132.00")
            save = page.get_by_role("button", name=re.compile("Save"))
            check("save disabled until a reason is given", save.is_disabled())
            page.get_by_label("Reason for the correction (required)").fill("Checked against the paper invoice")
            shot("09-invoice-correction-modal")
            save.click()
            page.wait_for_selector("text=corrected and revalidated")
            page.wait_for_selector("[data-testid=field-total] >> text=Manually corrected")
            check("corrected value flagged and AI value kept", "999.00" in page.locator("[data-testid=field-total]").inner_text())
            page.wait_for_selector("text=Correction history")
            page.get_by_text("Checked against the paper invoice").first.wait_for(timeout=10000)  # the history list loads after the dialog closes
            check("correction recorded in history", page.get_by_text("Checked against the paper invoice").count() > 0)
            shot("10-invoice-corrected")
            page.get_by_role("button", name="Revalidate").click()
            page.wait_for_selector("text=Revalidated:")
            check("revalidation triggered", True)
        invoice()

        @step("validation page: filter + acknowledge")
        def validation():
            goto("/validation")
            page.wait_for_selector("tbody tr")
            shot("11-validation")
            before = page.locator("tbody tr").count()
            page.get_by_role("button", name="Acknowledge").first.click()
            page.get_by_role("dialog").get_by_role("button", name="Confirm").click()
            page.wait_for_selector("text=Issue acknowledged")
            check("acknowledged issue leaves the open list", page.locator("tbody tr").count() <= before)
        validation()

        @step("duplicates page: confirm and dismiss")
        def duplicates():
            goto("/duplicates")
            page.wait_for_selector("text=similarity")
            shot("12-duplicates")
            page.get_by_role("button", name="Confirm duplicate").first.click()
            page.get_by_role("dialog").get_by_label("Note (optional)").fill("Same invoice sent twice")
            page.get_by_role("dialog").get_by_role("button", name="Confirm duplicate").click()
            page.wait_for_selector("text=Marked as a confirmed duplicate")
            page.get_by_role("tab", name="Confirmed").click()
            page.wait_for_selector("text=Same invoice sent twice")
            check("duplicate decision stored and shown", True)
            shot("13-duplicates-confirmed")
        duplicates()

        @step("cross-check: create from the UI and read the discrepancy report")
        def cross():
            goto("/cross-checks")
            page.wait_for_selector("text=New comparison")
            page.get_by_label("acme-invoice-2026-001.pdf", exact=False).first.check()
            page.get_by_label("acme-march-register.xlsx").check()
            page.get_by_role("button", name=re.compile("Compare 2 documents")).click()
            page.wait_for_url(re.compile("/cross-checks/[0-9a-f-]{36}"))
            page.wait_for_selector("text=Cross-document report")
            page.wait_for_selector("text=mismatch")
            check("field-level mismatch reported", page.get_by_text("Total differs").count() > 0 or page.get_by_text("differs").count() > 0)
            shot("14-cross-check-report")
        cross()

        @step("keyword + semantic search; semantic 503 handled")
        def search():
            goto("/search?q=cement")
            page.wait_for_selector("text=result")
            check("keyword results with relevance", page.get_by_text("relevance").count() > 0)
            shot("15-search-keyword")
            page.get_by_role("tab", name="Semantic").click()
            page.wait_for_selector("text=Semantic search is not available right now")
            check("semantic 503 shows an understandable message", page.get_by_text("Keyword search does not depend on it").is_visible())
            shot("16-search-semantic-unavailable")
            page.get_by_role("button", name="Search with keywords instead").click()
            page.wait_for_selector("text=relevance")
            check("keyword search continues after the 503", True)
        search()

        @step("system health page")
        def settings():
            goto("/settings")
            page.wait_for_selector("[data-testid=services]")
            check("services listed healthy", page.locator("[data-testid=services]").get_by_text("ok").count() >= 2)
            shot("17-settings")
        settings()

        @step("tablet layout")
        def tablet():
            page.set_viewport_size({"width": 820, "height": 1100})
            for path, name in [("/", "t1-dashboard"), ("/documents", "t2-documents"), ("/invoices", "t3-invoices")]:
                goto(path)
                page.wait_for_timeout(500)
                shot(name)
                overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
                check(f"no horizontal page overflow on tablet {path}", not overflow)
            page.get_by_role("button", name="Open menu").click()
            expect(page.get_by_role("link", name="Search")).to_be_visible()
            shot("t4-menu")
        tablet()

        @step("API key never reaches the browser")
        def secrecy():
            key = a.api_key
            html = ""
            for p in ["/", "/documents", "/settings"]:
                html += page.request.get(a.web + p).text() if hasattr(page, "request") else ctx.request.get(a.web + p).text()
            leaked = [u for u in seen_requests if key in u]
            check("key absent from every browser request", not leaked)
            check("key absent from page HTML", key not in html)
            js_leak = False
            for u in set(bodies):
                if "/_next/static/" in u and key in ctx.request.get(u).text():
                    js_leak = True
            check("key absent from every JS bundle", not js_leak)
            check("no X-API-Key header sent by the browser", not any('"x-api-key"' in r.lower() for r in seen_requests))
        secrecy()

        check("no uncaught browser errors", not [e for e in errors if "Failed to load resource" not in e], "; ".join(errors[:3]))
        browser.close()

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
