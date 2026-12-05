#!/usr/bin/env python3
"""Full-pipeline benchmark: one multi-invoice PDF of N pages (default 1000) through the REAL application stack.

    cd backend && python ../evaluation/scripts/run_pipeline_benchmark.py --pages 1000 [--tag m8] [--db docai_bench]

Needs PostgreSQL (with pgvector) and Redis like the integration tests. It creates a throw-away database (dropped and recreated), runs the
Alembic migrations, uploads the PDF through POST /api/v1/documents and runs the worker task in-process (the same function the RQ worker
calls): text extraction -> layout/table detection -> invoice segmentation -> extraction -> grounding -> validation -> duplicate checks ->
(optional) embedding. Then it measures the result: wall time per stage, peak memory, failures, extraction accuracy against the generator's
ground truth, and the database (row counts, size, timing of the main queries).

The document is DIGITAL (text layer) and SYNTHETIC; scans are not part of this run (OCR speed is reported by run_ocr_eval.py).
Nothing is estimated: every number in the report comes from this run.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import random
import resource
import statistics
import sys
import tempfile
import threading
import time
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "evaluation" / "independent"))

ap = argparse.ArgumentParser()
ap.add_argument("--pages", type=int, default=1000)
ap.add_argument("--tag", default="m8")
ap.add_argument("--db", default="docai_bench")
ap.add_argument("--seed", type=int, default=20261202)
ap.add_argument("--embeddings", choices=["none", "hashing"], default="hashing", help="hashing = lexical stand-in, only to time the indexing stage; NOT a semantic result")
ap.add_argument("--admin-url", default=os.environ.get("TEST_ADMIN_DATABASE_URL", "postgresql+psycopg://docai:docai@localhost:5432/postgres"))
ap.add_argument("--redis-url", default=os.environ.get("TEST_REDIS_URL", "redis://localhost:6380/14"))
args = ap.parse_args()

DB_URL = args.admin_url.rsplit("/", 1)[0] + "/" + args.db
UPLOADS = tempfile.mkdtemp(prefix="docai-bench-")
KEY = "benchmark-api-key-0123456789abcdef"
os.environ.update(DATABASE_URL=DB_URL, REDIS_URL=args.redis_url, API_KEY=KEY, UPLOAD_DIR=UPLOADS, MAX_UPLOAD_MB="100", LOG_LEVEL="WARNING",
                  EMBEDDING_PROVIDER="none")

import pymupdf  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

import generator as gen  # noqa: E402


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


class Sampler(threading.Thread):
    """Samples the current (not peak) resident memory of this process every 0.25 s so the report can show a curve, not only the peak."""

    def __init__(self):
        super().__init__(daemon=True)
        self.samples: list[tuple[float, float]] = []
        self.stop = threading.Event()
        self.t0 = time.perf_counter()

    def run(self):
        while not self.stop.wait(0.25):
            try:
                with open("/proc/self/statm") as f:
                    rss = int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1e6
            except OSError:
                return
            self.samples.append((time.perf_counter() - self.t0, rss))


def build_pdf(path: Path, pages: int, seed: int) -> list[gen.Inv]:
    rng = random.Random(seed)
    doc = pymupdf.open()
    invs: list[gen.Inv] = []
    total = 0
    i = 0
    while total < pages:
        st = gen.DEV_STYLES[i % len(gen.DEV_STYLES)]
        kind = "credit_note" if i % 25 == 24 else "invoice"
        inv = gen.make_invoice(rng, st, n_items=rng.choice([3, 4, 5, 6, 8, 12, 24, 40]), kind=kind, serial=i)
        pen = gen.Pen(doc, st.font_size)
        used = gen.render_invoice(pen, st, inv, total)
        inv.pages = (total + 1, total + used)
        gen.footers(pen, st, total, used)
        total += used
        invs.append(inv)
        i += 1
    doc.save(str(path), deflate=True)
    doc.close()
    return invs


def main() -> int:
    workdir = Path(tempfile.mkdtemp(prefix="docai-bench-src-"))
    t = time.perf_counter()
    pdf_path = workdir / "benchmark.pdf"
    invs = build_pdf(pdf_path, args.pages, args.seed)
    n_pages = pymupdf.open(str(pdf_path)).page_count
    size_mb = pdf_path.stat().st_size / 1e6
    print(f"generated {len(invs)} invoices / {n_pages} pages / {size_mb:.1f} MB in {time.perf_counter() - t:.1f}s", flush=True)

    admin = create_engine(args.admin_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f"DROP DATABASE IF EXISTS {args.db} WITH (FORCE)"))
        c.execute(text(f"CREATE DATABASE {args.db}"))
    admin.dispose()
    command.upgrade(Config(str(ROOT / "backend" / "alembic.ini")), "head")
    from redis import Redis

    Redis.from_url(args.redis_url).flushdb()

    from fastapi.testclient import TestClient

    from app.core.config import get_settings
    from app.main import create_app
    from app.workers.tasks import process_document

    get_settings.cache_clear() if hasattr(get_settings, "cache_clear") else None
    baseline_mb = rss_mb()
    sampler = Sampler()
    sampler.start()
    report: dict = {"tag": args.tag, "type": "pipeline_benchmark", "synthetic": True, "digital_only": True}
    failures: list[str] = []

    with TestClient(create_app(), headers={"X-API-Key": KEY}) as client:
        t_up = time.perf_counter()
        r = client.post("/api/v1/documents", files=[("files", ("benchmark.pdf", pdf_path.read_bytes(), "application/pdf"))])
        upload_s = time.perf_counter() - t_up
        if r.status_code != 202:
            print("upload failed", r.status_code, r.text[:300])
            return 1
        doc_id = r.json()["results"][0]["document_id"]
        t_proc = time.perf_counter()
        try:
            process_document(doc_id)
        except Exception as exc:  # noqa: BLE001
            failures.append(f"process_document raised {type(exc).__name__}: {exc}")
        process_s = time.perf_counter() - t_proc
        peak_after_process = rss_mb()

        doc = client.get(f"/api/v1/documents/{doc_id}").json()
        events = client.get(f"/api/v1/documents/{doc_id}/events", params={"page_size": 200}).json()["items"]
        stages = {}
        for e in events:
            if e.get("duration_ms") is not None:
                stages[e["stage"]] = stages.get(e["stage"], 0) + e["duration_ms"] / 1000
        # ------------------------------------------------------------ accuracy against the ground truth
        got, page = [], 1
        while True:
            body = client.get("/api/v1/invoices", params={"document_id": doc_id, "page_size": 100, "page": page}).json()
            got += body["items"]
            if page >= body["pages"]:
                break
            page += 1
        by_num = {g["invoice_number"]: g for g in got if g.get("invoice_number")}
        found = fields_ok = fields_n = exact = boundaries_ok = 0
        for inv in invs:
            g = by_num.get(inv.number)
            if not g:
                continue
            found += 1
            truth = inv.truth()["fields"]
            ok_all = True
            for k, v in truth.items():
                p = g.get(k)
                same = (v is None and p is None) or (v is not None and p is not None and (str(p) == str(v) or _num_eq(p, v)))
                fields_n += 1
                fields_ok += same
                ok_all &= same
            exact += ok_all
            boundaries_ok += (g.get("page_start"), g.get("page_end")) == tuple(inv.pages)
        report["accuracy"] = {"invoices_in_ground_truth": len(invs), "invoices_extracted": len(got), "matched_by_number": found,
                              "field_accuracy_pct_on_matched": round(100 * fields_ok / max(fields_n, 1), 2), "invoices_all_fields_exact_pct": round(100 * exact / len(invs), 2),
                              "page_ranges_exact_pct": round(100 * boundaries_ok / len(invs), 2), "extra_invoices_not_in_truth": len(got) - found}

        # ------------------------------------------------------------ indexing stage (lexical stand-in, timing only)
        index_s = None
        if args.embeddings == "hashing":
            from app.services.search import embeddings as emb

            os.environ["EMBEDDING_PROVIDER"] = "hashing"
            get_settings.cache_clear() if hasattr(get_settings, "cache_clear") else None
            t0 = time.perf_counter()
            res = client.post("/api/v1/search/semantic/reindex", params={"limit": 5000})
            index_s = time.perf_counter() - t0
            report["indexing"] = {"seconds": round(index_s, 2), "status": res.status_code, "result": res.json() if res.status_code == 200 else res.text[:200],
                                  "note": "hashing provider: times the chunking + DB writes, says nothing about semantic quality"}

        # ------------------------------------------------------------ database performance
        eng = create_engine(DB_URL)
        with eng.connect() as c:
            counts = {t: c.execute(text(f"SELECT count(*) FROM {t}")).scalar() for t in ("documents", "document_pages", "invoices", "line_items", "validation_runs", "validation_issues",
                                                                                           "duplicate_candidates", "invoice_embeddings", "processing_events")
                      if c.execute(text("SELECT to_regclass(:n)"), {"n": t}).scalar()}
            db_mb = c.execute(text("SELECT pg_database_size(current_database())")).scalar() / 1e6
            layout_mb = c.execute(text("SELECT coalesce(sum(pg_column_size(layout)),0) FROM document_pages")).scalar() / 1e6
        q = {}

        def timed(name, fn, n=15):
            xs = []
            for _ in range(n):
                t0 = time.perf_counter()
                resp = fn()
                xs.append((time.perf_counter() - t0) * 1000)
                if resp.status_code != 200:
                    failures.append(f"{name}: HTTP {resp.status_code}")
                    break
            q[name] = {"median_ms": round(statistics.median(xs), 1), "p95_ms": round(sorted(xs)[int(0.95 * (len(xs) - 1))], 1), "runs": len(xs)}

        some = got[len(got) // 2]
        timed("list invoices (page 1, 25)", lambda: client.get("/api/v1/invoices", params={"page_size": 25}))
        timed("list invoices filtered by supplier", lambda: client.get("/api/v1/invoices", params={"supplier": (some.get("supplier_name") or "a")[:6], "page_size": 25}))
        timed("invoice detail with line items", lambda: client.get(f"/api/v1/invoices/{some['id']}"))
        timed("keyword search (all words)", lambda: client.get("/api/v1/search/keyword", params={"q": "steel cable", "page_size": 25}))
        if args.embeddings == "hashing":
            timed("semantic search (hashing stand-in)", lambda: client.get("/api/v1/search/semantic", params={"q": "steel cable", "page_size": 25}))
            timed("hybrid search (hashing stand-in)", lambda: client.get("/api/v1/search/hybrid", params={"q": "steel cable", "page_size": 25}))
        timed("document page text", lambda: client.get(f"/api/v1/documents/{doc_id}/pages", params={"page_size": 50}), n=10)
        report["database"] = {"row_counts": counts, "database_size_mb": round(db_mb, 1), "page_layout_json_mb": round(layout_mb, 2), "query_timings": q}

        review = sum(1 for g in got if g.get("review_status") == "needs_review")
        report["results"] = {"document_status": doc.get("status"), "pages": n_pages, "pdf_mb": round(size_mb, 1), "invoices_generated": len(invs), "invoices_extracted": len(got),
                             "invoices_flagged_for_review": review, "page_errors": doc.get("error_pages") or doc.get("failed_pages"), "failures": failures}
    sampler.stop.set()
    peak = max([s[1] for s in sampler.samples] + [peak_after_process])
    report["timing"] = {"upload_seconds": round(upload_s, 2), "processing_seconds": round(process_s, 2), "seconds_per_page": round(process_s / n_pages, 4),
                        "pages_per_second": round(n_pages / process_s, 1), "stage_seconds_from_events": {k: round(v, 2) for k, v in stages.items()}}
    report["memory"] = {"baseline_rss_mb_after_import": round(baseline_mb, 1), "peak_rss_mb": round(max(peak, rss_mb()), 1), "samples": [(round(a, 1), round(b)) for a, b in sampler.samples[:: max(1, len(sampler.samples) // 60)]]}
    report["environment"] = {"python": platform.python_version(), "platform": platform.platform(), "cpus": os.cpu_count(), "seed": args.seed,
                             "embedding_provider_during_indexing": args.embeddings}
    out = ROOT / "evaluation" / "reports"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"m8_pipeline_benchmark_{args.tag}.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    (out / f"m8_pipeline_benchmark_{args.tag}.md").write_text(render(report), encoding="utf-8")
    print(render(report))
    return 0 if not failures and doc.get("status") in ("completed", "done", "processed", "needs_review") else 1


def _num_eq(a, b) -> bool:
    try:
        return Decimal(str(a)) == Decimal(str(b))
    except Exception:  # noqa: BLE001
        return False


def render(r: dict) -> str:
    t, m, a, d, res = r["timing"], r["memory"], r["accuracy"], r["database"], r["results"]
    L = [f"# Pipeline benchmark ({r['tag']}): {res['pages']} pages, {res['invoices_generated']} invoices (synthetic, digital)", "",
         f"Document status **{res['document_status']}**; failures: {res['failures'] or 'none'}; page errors: {res['page_errors']}.", "",
         "## Time and memory", "",
         f"* processing {t['processing_seconds']} s for {res['pages']} pages = {t['seconds_per_page']} s/page ({t['pages_per_second']} pages/s); upload {t['upload_seconds']} s",
         f"* stage seconds (from processing events): {t['stage_seconds_from_events']}",
         f"* peak memory {m['peak_rss_mb']} MB (after importing the app: {m['baseline_rss_mb_after_import']} MB)", "",
         "## Extraction against ground truth", "",
         f"* extracted {a['invoices_extracted']} invoices for {a['invoices_in_ground_truth']} generated; matched by number {a['matched_by_number']}; extra {a['extra_invoices_not_in_truth']}",
         f"* field accuracy {a['field_accuracy_pct_on_matched']}% on matched; invoices with every field exact {a['invoices_all_fields_exact_pct']}%; page ranges exact {a['page_ranges_exact_pct']}%",
         f"* flagged for review: {res['invoices_flagged_for_review']}", "",
         "## Database", "", f"* row counts {d['row_counts']}; database {d['database_size_mb']} MB, of which page layout JSON {d['page_layout_json_mb']} MB", "",
         "| Query | median ms | p95 ms | runs |", "|---|---|---|---|"]
    L += [f"| {k} | {v['median_ms']} | {v['p95_ms']} | {v['runs']} |" for k, v in d["query_timings"].items()]
    if "indexing" in r:
        L += ["", f"Indexing: {r['indexing']['seconds']} s ({r['indexing']['note']}).", f"Result: {r['indexing']['result']}"]
    L += ["", "Synthetic digital PDF; scans/OCR not included. Single run on one machine."]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    sys.exit(main())
