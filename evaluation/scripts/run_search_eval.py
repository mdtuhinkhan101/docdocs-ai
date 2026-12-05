"""Measured evaluation of Milestone 6 search (keyword + semantic) on a labelled SYNTHETIC corpus.

Usage (from backend/, PostgreSQL with pgvector must be running):
    PYTHONPATH=. python ../evaluation/scripts/run_search_eval.py <tag>

Creates and drops its own database `docai_eval` (never touches your data).
What is and is not measured:
  * keyword: precision/recall against ground truth computed with the engine's own word-prefix semantics, so it checks that
    indexing, punctuation handling, line items and page text work, NOT linguistic relevance.
  * semantic: Precision@K / Recall@K against category labels written by the same author as the system. It runs with the real
    all-MiniLM-L6-v2 model ONLY if sentence-transformers and the model weights are available here. Otherwise it reports
    NOT RUN and, separately, a baseline with the lexical 'hashing' provider that is clearly NOT semantic.
  * timings are in-process (FastAPI TestClient, no network) on this machine, with a database of the stated size.
"""

import json
import os
import platform
import random
import statistics
import sys
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))
ADMIN_URL = os.environ.get("EVAL_ADMIN_URL", "postgresql+psycopg://docai:docai@localhost:5432/postgres")
EVAL_URL = ADMIN_URL.rsplit("/", 1)[0] + "/docai_eval"
os.environ.update(DATABASE_URL=EVAL_URL, API_KEY="evaluation-only-key-0123456789", REDIS_URL="redis://localhost:6380/14", EMBEDDING_PROVIDER="none", LOG_LEVEL="ERROR")

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.models import Document, DocumentPage, Invoice, LineItem  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.search import embeddings as emb  # noqa: E402
from tests.search_corpus import CATEGORIES, KEYWORD_QUERIES, SEMANTIC_QUERIES, build_corpus, keyword_relevant, seed_corpus  # noqa: E402

KS = (1, 3, 5, 10)
S = get_settings()
HDR = {"X-API-Key": S.api_key}


def pct(values, p):
    v = sorted(values)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))]


def timing(samples):
    return {"n": len(samples), "median_ms": round(statistics.median(samples), 2), "p95_ms": round(pct(samples, 95), 2), "max_ms": round(max(samples), 2)}


def fresh_database():
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text("DROP DATABASE IF EXISTS docai_eval WITH (FORCE)"))
        c.execute(text("CREATE DATABASE docai_eval"))
    admin.dispose()
    command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")
    return create_engine(EVAL_URL)


def drop_database():
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text("DROP DATABASE IF EXISTS docai_eval WITH (FORCE)"))
    admin.dispose()


def fetch_all(client, path, params):
    keys, took, page = [], [], 1
    while True:
        r = client.get(path, params={**params, "page": page, "page_size": 100}, headers=HDR)
        r.raise_for_status()
        b = r.json()
        took.append(b["took_ms"])
        keys += [h["invoice"]["invoice_number"] for h in b["items"]]
        if page >= b["pages"]:
            return keys, took
        page += 1


# --------------------------------------------------------------------------- keyword
def eval_keyword(client, corpus):
    rows, lat = [], []
    tp = fp = fn = 0
    for q in KEYWORD_QUERIES:
        rel = keyword_relevant(corpus, q)
        got, _ = fetch_all(client, "/api/v1/search/keyword", {"q": q})
        gs = set(got)
        t, f_p, f_n = len(gs & rel), len(gs - rel), len(rel - gs)
        tp, fp, fn = tp + t, fp + f_p, fn + f_n
        times = []
        for _ in range(7):
            t0 = time.perf_counter()
            client.get("/api/v1/search/keyword", params={"q": q, "page_size": 20}, headers=HDR)
            times.append((time.perf_counter() - t0) * 1000)
        lat += times
        top1 = None
        if q.upper().startswith("INV-"):  # exact invoice number: is it ranked first?
            top1 = bool(got) and got[0] == q.upper()
        rows.append({"query": q, "relevant": len(rel), "returned": len(gs), "tp": t, "fp": f_p, "fn": f_n, "exact_number_ranked_first": top1})
    return {"queries": len(rows), "micro_precision": round(tp / (tp + fp), 4) if tp + fp else None, "micro_recall": round(tp / (tp + fn), 4) if tp + fn else None,
            "total_tp_fp_fn": [tp, fp, fn], "per_query": rows, "latency_http_inprocess": timing(lat)}


# --------------------------------------------------------------------------- semantic
def semantic_metrics(client, corpus, label):
    by_cat = {c: {i.key for i in corpus if i.category == c} for c in CATEGORIES}
    per_q, lat = [], []
    agg = {k: {"p": [], "r": []} for k in KS}
    rr = []
    for q, cat in SEMANTIC_QUERIES:
        rel = by_cat[cat]
        r = client.get("/api/v1/search/semantic", params={"q": q, "page_size": max(KS)}, headers=HDR)
        r.raise_for_status()
        ranked = [h["invoice"]["invoice_number"] for h in r.json()["items"]]
        row = {"query": q, "category": cat, "top5": ranked[:5]}
        for k in KS:
            hits = len(set(ranked[:k]) & rel)
            row[f"p@{k}"], row[f"r@{k}"] = round(hits / k, 3), round(hits / len(rel), 3)
            agg[k]["p"].append(hits / k)
            agg[k]["r"].append(hits / len(rel))
        first = next((i for i, key in enumerate(ranked, 1) if key in rel), None)
        rr.append(1 / first if first else 0.0)
        row["first_relevant_rank"] = first
        per_q.append(row)
        for _ in range(7):
            t0 = time.perf_counter()
            client.get("/api/v1/search/semantic", params={"q": q, "page_size": 10}, headers=HDR)
            lat.append((time.perf_counter() - t0) * 1000)
    return {"label": label, "queries": len(per_q), "relevant_per_query": 5,
            **{f"precision@{k}": round(statistics.mean(agg[k]["p"]), 4) for k in KS}, **{f"recall@{k}": round(statistics.mean(agg[k]["r"]), 4) for k in KS},
            "mrr": round(statistics.mean(rr), 4), "per_query": per_q, "latency_http_inprocess_incl_query_embedding_cached_after_first": timing(lat)}


def run_semantic(engine, client, corpus, provider):
    S.embedding_provider = provider
    emb.reset_embedder_cache()
    t0 = time.perf_counter()
    try:
        e = emb.get_embedder(S)
    except emb.EmbedderUnavailable as exc:
        return {"status": "NOT RUN", "provider": provider, "reason": str(exc)}
    load_s = time.perf_counter() - t0
    with Session(engine) as db:
        db.execute(text("DELETE FROM invoice_embeddings"))
        invs = db.query(Invoice).all()
        from sqlalchemy.orm import selectinload  # noqa: F401

        t1 = time.perf_counter()
        res = emb.index_invoices(db, invs, S)
        wall = time.perf_counter() - t1
        db.commit()
        n = res.created
    # a second pass must not regenerate anything
    with Session(engine) as db:
        again = emb.index_invoices(db, db.query(Invoice).all(), S)
        db.commit()
    m = semantic_metrics(client, corpus, f"{provider}: {e.name}")
    qtimes = []
    for q, _ in SEMANTIC_QUERIES[:8]:
        emb.query_cache._d.clear()
        t = time.perf_counter()
        e.embed([q])
        qtimes.append((time.perf_counter() - t) * 1000)
    return {"status": "RUN", "provider": provider, "model": e.name, "is_semantic": e.is_semantic, "model_load_seconds": round(load_s, 3),
            "embedding": {"invoices_embedded": n, "embedding_seconds": round(res.seconds_embedding, 3), "wall_seconds_including_db_writes": round(wall, 3),
                          "ms_per_invoice": round(1000 * res.seconds_embedding / max(n, 1), 3), "second_pass": again.as_dict(), "single_query_embedding_ms": timing(qtimes)},
            "metrics": m}


# --------------------------------------------------------------------------- scale
def add_filler(engine, n, offset):
    rng = random.Random(offset)
    words = [w for items in CATEGORIES.values() for d in items for w in d.split()]
    with Session(engine) as db:
        for i in range(n):
            doc = Document(original_name=f"filler{offset + i}.pdf", stored_path="x", sha256=f"{offset + i:064x}", file_type="pdf", size_bytes=1, status="completed", page_count=1, pages_done=1)
            db.add(doc)
            db.flush()
            items = [" ".join(rng.sample(words, 4)) for _ in range(rng.randint(2, 5))]
            db.add(DocumentPage(document_id=doc.id, page_number=1, method="text_layer", status="done", content="Invoice " + " ".join(items) + " " + " ".join(rng.sample(words, 30))))
            inv = Invoice(document_id=doc.id, is_current=True, page_start=1, page_end=1, invoice_number=f"F-{offset + i:06d}", invoice_date=date(2026, rng.randint(1, 12), rng.randint(1, 28)),
                          supplier_name=f"{rng.choice(words)} {rng.choice(words)} Ltd", customer_name=f"{rng.choice(words)} Co", total=Decimal(rng.randint(10, 9999)), currency="USD", review_status="ok")
            inv.line_items = [LineItem(position=k + 1, description=d) for k, d in enumerate(items)]
            db.add(inv)
            if i % 500 == 499:
                db.commit()
        db.commit()
        db.execute(text("ANALYZE"))
        db.commit()


def eval_scale(engine, client):
    out = []
    have = 40
    for target in (2_000, 10_000):
        t0 = time.perf_counter()
        add_filler(engine, target - have, have)
        build = time.perf_counter() - t0
        have = target
        lat = {}
        for name, params in (("common_word", {"q": "steel"}), ("two_words", {"q": "cement bags"}), ("invoice_number", {"q": "INV-2026-007"}),
                             ("prefix", {"q": "elec"}), ("with_filters", {"q": "steel", "currency": "USD", "min_amount": "100", "date_from": "2026-02-01"})):
            times, total = [], None
            for _ in range(15):
                t = time.perf_counter()
                r = client.get("/api/v1/search/keyword", params={**params, "page_size": 20}, headers=HDR)
                times.append((time.perf_counter() - t) * 1000)
                total = r.json()["total"]
            lat[name] = {**timing(times), "matches": total}
        out.append({"invoices_in_database": target, "seconds_to_generate_filler": round(build, 1), "keyword_latency": lat})
    return out


def main(tag):
    engine = fresh_database()
    corpus = build_corpus()
    with Session(engine) as db:
        seed_corpus(db, corpus)
    app = create_app()
    result = {"python": platform.python_version(), "corpus": {"invoices": len(corpus), "categories": len(CATEGORIES), "keyword_queries": len(KEYWORD_QUERIES), "semantic_queries": len(SEMANTIC_QUERIES)}}
    with TestClient(app) as client:
        result["keyword"] = eval_keyword(client, corpus)
        real = run_semantic(engine, client, corpus, "sentence-transformers")
        result["semantic_real_model"] = real
        result["semantic_lexical_baseline_NOT_SEMANTIC"] = run_semantic(engine, client, corpus, "hashing")
        S.embedding_provider = "none"
        result["scale_keyword"] = eval_scale(engine, client)
    drop_database()
    out_dir = ROOT / "evaluation" / "reports"
    (out_dir / f"m6_search_eval_{tag}.json").write_text(json.dumps(result, indent=2))
    (out_dir / f"m6_search_eval_{tag}.md").write_text(render(result, tag))
    print(render(result, tag))


def render(r, tag):
    k, real, base = r["keyword"], r["semantic_real_model"], r["semantic_lexical_baseline_NOT_SEMANTIC"]
    L = [f"# M6 search evaluation ({tag}, Python {r['python']})", "",
         f"**Synthetic data only**: {r['corpus']['invoices']} invoices in {r['corpus']['categories']} categories, labels written by the same author as the system. "
         "These numbers are not an estimate of real-world search quality.", "", "## Keyword search (PostgreSQL full-text, GIN)", "",
         f"{k['queries']} queries; micro precision **{k['micro_precision']:.1%}**, micro recall **{k['micro_recall']:.1%}** "
         f"(TP/FP/FN = {k['total_tp_fp_fn']}). Ground truth uses the engine's own word-prefix semantics, so this verifies indexing/normalisation, not linguistic relevance.",
         f"HTTP latency (in-process, {k['latency_http_inprocess']['n']} requests, 40-invoice DB): median {k['latency_http_inprocess']['median_ms']} ms, p95 {k['latency_http_inprocess']['p95_ms']} ms, max {k['latency_http_inprocess']['max_ms']} ms.", "",
         "| Query | Relevant | Returned | TP | FP | FN |", "|---|---|---|---|---|---|"]
    L += [f"| {q['query']} | {q['relevant']} | {q['returned']} | {q['tp']} | {q['fp']} | {q['fn']} |" for q in k["per_query"]]
    L += ["", "## Semantic search (all-MiniLM-L6-v2 + pgvector cosine)", ""]
    if real["status"] != "RUN":
        L += [f"**NOT RUN in this environment.** Reason: {real['reason']}", "",
              "No semantic-quality number (Precision@K / Recall@K) or real embedding time is reported because none was measured. "
              "Run this script on a machine that has `pip install sentence-transformers` and internet access to download the model once.", ""]
    else:
        L += semantic_md(real)
    L += ["", "### Lexical stand-in baseline (provider `hashing`) - NOT semantic", "",
          "Hashed word/trigram vectors. Included only to show the pgvector pipeline end to end and to give a lexical reference point; it says nothing about MiniLM quality.", ""]
    L += semantic_md(base) if base["status"] == "RUN" else [f"NOT RUN: {base['reason']}"]
    L += ["", "## Keyword latency vs database size (in-process HTTP, 15 requests per query)", "", "| Invoices | Query | Matches | Median ms | p95 ms | Max ms |", "|---|---|---|---|---|---|"]
    for s in r["scale_keyword"]:
        for name, v in s["keyword_latency"].items():
            L.append(f"| {s['invoices_in_database']} | {name} | {v['matches']} | {v['median_ms']} | {v['p95_ms']} | {v['max_ms']} |")
    return "\n".join(L) + "\n"


def semantic_md(x):
    m = x["metrics"]
    e = x["embedding"]
    L = [f"Provider `{x['provider']}`, model `{x['model']}`, is_semantic={x['is_semantic']}. Model load {x['model_load_seconds']} s. "
         f"Embedded {e['invoices_embedded']} invoices in {e['embedding_seconds']} s ({e['ms_per_invoice']} ms/invoice; {e['wall_seconds_including_db_writes']} s wall incl. DB writes). "
         f"Second pass regenerated: {e['second_pass']['created'] + e['second_pass']['updated']} (unchanged {e['second_pass']['unchanged']}). "
         f"Single query embedding median {e['single_query_embedding_ms']['median_ms']} ms.", "",
         f"{m['queries']} queries, 5 relevant invoices each. MRR {m['mrr']}.", "", "| K | Precision@K | Recall@K |", "|---|---|---|"]
    L += [f"| {k} | {m[f'precision@{k}']:.3f} | {m[f'recall@{k}']:.3f} |" for k in KS]
    L += ["", f"Search latency (HTTP in-process, cached query vectors): median {m['latency_http_inprocess_incl_query_embedding_cached_after_first']['median_ms']} ms, "
          f"p95 {m['latency_http_inprocess_incl_query_embedding_cached_after_first']['p95_ms']} ms.", "",
          "| Query | Expected category | P@5 | R@5 | First relevant rank |", "|---|---|---|---|---|"]
    L += [f"| {q['query']} | {q['category']} | {q['p@5']} | {q['r@5']} | {q['first_relevant_rank']} |" for q in m["per_query"]]
    return L


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "run")
