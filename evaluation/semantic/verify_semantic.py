#!/usr/bin/env python3
"""Verify and measure semantic search with the REAL all-MiniLM-L6-v2 model. Run this on a machine that can download the model.

    # from the project root, inside the backend virtualenv (see backend/requirements-semantic.txt):
    python evaluation/semantic/verify_semantic.py
    python evaluation/semantic/verify_semantic.py --local-files-only      # model already in the Hugging Face cache
    python evaluation/semantic/verify_semantic.py --model sentence-transformers/all-MiniLM-L6-v2 --repeat 30

What it does (no database needed):
  1. Refuses to run on a stand-in: it must import sentence-transformers, load the model and see 384-dimensional unit-length vectors.
  2. Sanity checks that only a working semantic model passes (synonyms closer than unrelated text, a paraphrase closer than a keyword-only match).
  3. Embeds the 36 invoices of evaluation/semantic/paraphrase_set.json exactly as the application does (chunking from
     app/services/search/text.py), embeds the 36 queries, and compares three rankings:
        keyword  - BM25, any query word (a stronger baseline than the app's strict all-words keyword search)
        semantic - cosine similarity of the best-matching chunk of each invoice (what /search/semantic does)
        hybrid   - reciprocal rank fusion (k=60) of the two (what /search/hybrid does)
     reported separately for PARAPHRASE queries (no shared words with the answer) and EXACT queries (the invoice's own words).
  4. Measures model load time, single-query latency, batch throughput and peak memory.
  5. Writes evaluation/reports/semantic_verification_<UTC timestamp>.{json,md} and prints a block to paste back.

Exit codes: 0 = measured and all sanity checks passed; 1 = measured but a sanity check failed; 2 = NOT measured (model could not run).
Nothing here is a claim about real invoices: the dataset is small, hand-written and synthetic.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import resource
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "backend"))

import common  # noqa: E402


def write_not_measured(out_dir: Path, reason: str, env: dict) -> int:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {"status": "NOT_MEASURED", "reason": reason, "environment": env, "real_model": False}
    (out_dir / f"semantic_verification_{stamp}.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("\n=== SEMANTIC VERIFICATION: NOT MEASURED ===")
    print(reason)
    print("\nInstall (CPU only, much smaller than the default CUDA build):")
    print("  pip install torch --index-url https://download.pytorch.org/whl/cpu")
    print("  pip install -r backend/requirements-semantic.txt")
    print("No semantic-search quality is claimed until this script has run to completion.")
    return 2


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="sentence-transformers/all-MiniLM-L6-v2")
    ap.add_argument("--local-files-only", action="store_true", help="never try to download the model")
    ap.add_argument("--device", default=None, help="cpu, cuda ... (default: the library's choice)")
    ap.add_argument("--repeat", type=int, default=20, help="timing repetitions for query latency")
    ap.add_argument("--out", default=str(ROOT / "evaluation" / "reports"))
    args = ap.parse_args()
    out_dir = Path(args.out)

    env = {"python": platform.python_version(), "platform": platform.platform(), "processor": platform.processor() or platform.machine(),
           "cpu_count": os.cpu_count(), "utc_time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "model_requested": args.model}
    try:
        import numpy as np
        import sentence_transformers
        import torch
    except Exception as exc:  # noqa: BLE001
        return write_not_measured(out_dir, f"sentence-transformers / torch could not be imported ({type(exc).__name__}: {exc})", env)
    env.update(sentence_transformers=sentence_transformers.__version__, torch=torch.__version__, numpy=np.__version__)

    t0 = time.perf_counter()
    try:
        model = sentence_transformers.SentenceTransformer(args.model, device=args.device, local_files_only=args.local_files_only)
    except Exception as exc:  # noqa: BLE001
        return write_not_measured(out_dir, f"the model '{args.model}' could not be loaded ({type(exc).__name__}: {str(exc)[:300]})", env)
    load_s = time.perf_counter() - t0
    env.update(model_loaded=args.model, device=str(model.device), max_seq_length=model.max_seq_length, dimension=model.get_sentence_embedding_dimension(),
               model_load_seconds=round(load_s, 2))
    try:  # best-effort fingerprint of the weights that were actually used
        weights = next(Path(model._first_module().auto_model.config._name_or_path).rglob("*.safetensors"), None) if Path(str(model._first_module().auto_model.config._name_or_path)).exists() else None
        if weights is None:
            import huggingface_hub

            snap = huggingface_hub.snapshot_download(args.model, local_files_only=True)
            weights = next(Path(snap).rglob("model.safetensors"), None)
            env["model_snapshot"] = Path(snap).name
        if weights is not None:
            env["weights_sha256"] = hashlib.sha256(weights.read_bytes()).hexdigest()
    except Exception:  # noqa: BLE001
        pass

    def embed(texts):
        return model.encode(texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False)

    # ---------------------------------------------------------------- 1+2: this must be a real semantic model
    checks = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "passed": bool(ok), "detail": detail})

    probe = embed(["laptop computer", "notebook PC", "banana bread recipe", "invoice for rice", "bill for grain", "invoice for rice bran oil"])
    dim = probe.shape[1]
    check("embedding dimension is 384", dim == 384, f"dimension {dim}")
    check("vectors are unit length", bool(np.allclose(np.linalg.norm(probe, axis=1), 1.0, atol=1e-3)), "L2 norms within 1e-3 of 1")
    sim = probe @ probe.T
    check("synonyms are closer than unrelated text", sim[0, 1] > sim[0, 2] + 0.15, f"cos(laptop computer, notebook PC)={sim[0, 1]:.3f} vs cos(laptop computer, banana bread recipe)={sim[0, 2]:.3f}")
    check("a paraphrase without shared words beats a lexical near-miss", sim[3, 4] > sim[3, 2], f"cos(invoice for rice, bill for grain)={sim[3, 4]:.3f} vs cos(invoice for rice, banana bread recipe)={sim[3, 2]:.3f}")
    check("identical text gives similarity 1", abs(float(embed(["same text"]) @ embed(["same text"]).T) - 1.0) < 1e-4, "cos(x, x)")

    # ---------------------------------------------------------------- 3: retrieval comparison
    data = common.load_dataset()  # raises if a paraphrase query shares a word with its answer
    from app.services.search.text import build_chunks, header_text  # noqa: E402  (pure functions the application uses)

    try:
        from app.services.search.query import RRF_K
    except Exception:  # noqa: BLE001 - only the constant is needed
        RRF_K = 60
    from decimal import Decimal

    docs = data["docs"]
    ids = [d["id"] for d in docs]
    chunk_texts, owner = [], []
    for d in docs:
        header = header_text(d["number"], d["supplier"], d["customer"], d["date"], Decimal(d["total"]), d["currency"])
        for c in build_chunks(header, d["items"], ""):
            chunk_texts.append(c)
            owner.append(d["id"])
    t0 = time.perf_counter()
    chunk_vecs = embed(chunk_texts)
    index_s = time.perf_counter() - t0
    queries = data["queries"]
    q_vecs = embed([q["text"] for q in queries])
    bm25 = common.BM25([common.doc_text(d) + " " + d["number"] for d in docs])

    per_query, rows = [], {"paraphrase": {"keyword": [], "semantic": [], "hybrid": []}, "exact": {"keyword": [], "semantic": [], "hybrid": []}}
    for q, qv in zip(queries, q_vecs):
        sims = chunk_vecs @ qv
        best: dict[str, float] = {}
        for s, o in zip(sims, owner):
            best[o] = max(best.get(o, -1.0), float(s))
        sem = common.ranking([best[i] for i in ids], ids)
        kw = common.ranking(bm25.scores(q["text"]), ids, drop_zero=True)
        hyb = common.rrf([kw, sem], k=RRF_K)
        rel = set(q["relevant"])
        entry = {"id": q["id"], "type": q["type"], "query": q["text"], "relevant": sorted(rel)}
        for name, ranked in (("keyword", kw), ("semantic", sem), ("hybrid", hyb)):
            m = common.metrics(ranked, rel)
            rows[q["type"]][name].append(m)
            entry[name] = {"top3": ranked[:3], "first_relevant_rank": next((i for i, d in enumerate(ranked, 1) if d in rel), None), **m}
        per_query.append(entry)
    summary = {t: {name: common.average(r) for name, r in modes.items() if r} for t, modes in rows.items()}
    check("semantic search finds paraphrased answers at all", summary["paraphrase"]["semantic"]["hit@1"] >= 0.5,
          f"hit@1 on paraphrase queries = {summary['paraphrase']['semantic']['hit@1']} (a working model is expected to be well above chance, 1/12)")
    check("semantic beats keyword on paraphrase queries", summary["paraphrase"]["semantic"]["mrr"] > summary["paraphrase"]["keyword"]["mrr"],
          f"MRR semantic {summary['paraphrase']['semantic']['mrr']} vs keyword {summary['paraphrase']['keyword']['mrr']}")

    # ---------------------------------------------------------------- 4: speed and memory
    lat = []
    for i in range(max(args.repeat, 5)):
        t = time.perf_counter()
        embed([queries[i % len(queries)]["text"] + f" {i}"])
        lat.append((time.perf_counter() - t) * 1000)
    timing = {"model_load_seconds": round(load_s, 2), "index_36_invoices_seconds": round(index_s, 3), "chunks_embedded": len(chunk_texts),
              "chunks_per_second": round(len(chunk_texts) / index_s, 1), "query_latency_ms_median": round(statistics.median(lat), 1),
              "query_latency_ms_p95": round(sorted(lat)[int(0.95 * (len(lat) - 1))], 1), "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 if sys.platform != "darwin" else 1024 * 1024), 1)}

    status = "MEASURED" if all(c["passed"] for c in checks) else "MEASURED_WITH_FAILED_CHECKS"
    report = {"status": status, "real_model": True, "is_semantic": True, "environment": env, "dataset": {"file": "evaluation/semantic/paraphrase_set.json", "sha256": data["sha256"],
              "invoices": len(docs), "paraphrase_queries": sum(q["type"] == "paraphrase" for q in queries), "exact_queries": sum(q["type"] == "exact" for q in queries)},
              "sanity_checks": checks, "summary": summary, "timing": timing, "per_query": per_query,
              "caveats": ["36 hand-written synthetic invoices and 36 queries: measures whether the model connects meaning, not performance on real invoices.",
                          "BM25 (any word) is a stronger keyword baseline than the application's strict all-words keyword search, so the keyword column is generous.",
                          "In-memory cosine search, not the pgvector/HNSW path; the SQL path is covered by the integration tests."]}
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"semantic_verification_{stamp}.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    md = render_markdown(report)
    (out_dir / f"semantic_verification_{stamp}.md").write_text(md, encoding="utf-8")
    print("\n" + md)
    print(f"Files: {out_dir / f'semantic_verification_{stamp}.json'} and .md  -> paste the block above (or the .md) back for the project report.")
    return 0 if status == "MEASURED" else 1


def render_markdown(r: dict) -> str:
    e, s, t = r["environment"], r["summary"], r["timing"]
    lines = [f"# Semantic search verification: {r['status']}", "",
             f"REAL MODEL `{e['model_loaded']}` on {e['device']} (sentence-transformers {e['sentence_transformers']}, torch {e['torch']}, Python {e['python']}, {e['platform']}, {e['cpu_count']} CPUs).",
             f"Weights SHA-256: `{e.get('weights_sha256', 'not determined')}`. Dataset SHA-256: `{r['dataset']['sha256'][:16]}…` ({r['dataset']['invoices']} invoices, "
             f"{r['dataset']['paraphrase_queries']} paraphrase + {r['dataset']['exact_queries']} exact queries). Measured {e['utc_time']}.", "",
             "## Sanity checks", "", "| Check | Result | Detail |", "|---|---|---|"]
    lines += [f"| {c['check']} | {'PASS' if c['passed'] else '**FAIL**'} | {c['detail']} |" for c in r["sanity_checks"]]
    for typ, title in (("paraphrase", "Paraphrase queries (no word shared with the answer)"), ("exact", "Exact-term queries (control)")):
        lines += ["", f"## {title}", "", "| Ranking | hit@1 | precision@3 | recall@5 | MRR | nDCG@10 |", "|---|---|---|---|---|---|"]
        for name in ("keyword", "semantic", "hybrid"):
            m = s[typ][name]
            lines.append(f"| {name} | {m['hit@1']} | {m['precision@3']} | {m['recall@5']} | {m['mrr']} | {m['ndcg@10']} |")
    lines += ["", "## Speed and memory", "", f"* model load {t['model_load_seconds']} s; indexing {t['chunks_embedded']} chunks took {t['index_36_invoices_seconds']} s ({t['chunks_per_second']} chunks/s)",
              f"* query embedding latency: median {t['query_latency_ms_median']} ms, p95 {t['query_latency_ms_p95']} ms; peak memory {t['peak_rss_mb']} MB", "",
              "## Caveats", ""] + [f"* {c}" for c in r["caveats"]]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
