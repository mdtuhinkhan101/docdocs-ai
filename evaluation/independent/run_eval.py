"""Run the real reading + extraction pipeline on the independent corpus and score it against the ground truth.

    python evaluation/independent/run_eval.py --tag m8 [--backend backend] [--corpus DIR] [--provider rule_based|llm]
                                              [--only STYLE[,STYLE]] [--limit N] [--scans/--no-scans]

It uses the production code path minus the database: file -> page extractor (text layer / OCR + layout) -> page segmentation ->
provider -> grounding -> review rules. `--backend` points at any checkout of the backend (for example a git worktree of an
earlier milestone) so the SAME documents can be scored against different code versions.

Scoring rules (strict on purpose):
  * a field is correct if it equals the label after normalisation; a null label requires a null prediction;
  * "invented" = a value predicted where the label is null (the assessment: "without inventing values");
  * a line item is correct only if description, quantity, unit price and amount all match;
  * a document "succeeds" if reading and extraction finish without an exception.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import resource
import statistics
import sys
import time
import traceback
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIELDS = ("invoice_number", "invoice_date", "supplier_name", "customer_name", "subtotal", "tax", "total", "currency")
AMOUNTS = {"subtotal", "tax", "total"}


def norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().casefold()


def dec(v):
    try:
        return Decimal(str(v))
    except (InvalidOperation, ValueError, TypeError):
        return None


def field_equal(name: str, pred, truth) -> bool:
    if truth is None or pred is None:
        return truth is None and pred is None
    if name in AMOUNTS:
        return dec(pred) == dec(truth)
    if name == "invoice_date":
        return str(pred) == str(truth)
    return norm(pred) == norm(truth)


def item_key(d, q, u, a):
    return (norm(d), dec(q), dec(u), dec(a))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--backend", default=str(ROOT / "backend"))
    ap.add_argument("--corpus", default="")
    ap.add_argument("--provider", default="rule_based", choices=["rule_based", "llm"])
    ap.add_argument("--only", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-scans", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "evaluation" / "reports"))
    ap.add_argument("--heldout-only", action="store_true")
    args = ap.parse_args()

    os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://x:x@localhost/x")
    os.environ.setdefault("API_KEY", "evaluation-only-key-123456")
    backend = Path(args.backend).resolve()
    sys.path.insert(0, str(backend))
    sys.path.insert(0, str(HERE))

    import generator  # noqa: E402
    from app.core.config import Settings  # noqa: E402
    from app.services.ai.factory import build_provider  # noqa: E402
    from app.services.extractors.factory import open_extractor  # noqa: E402
    from app.services.invoices.service import process_segments, segment_document  # noqa: E402
    from app.services.invoices.types import SourcePage  # noqa: E402
    from app.services.ocr.runner import build_ocr_runner  # noqa: E402

    settings = Settings()
    if args.provider == "llm":
        from app.services.ai.llm import LLMProvider

        provider = LLMProvider(settings)  # needs LLM_PROVIDER, LLM_API_KEY, LLM_MODEL in the environment; raises if missing
    else:
        provider = build_provider(Settings(llm_provider="rule_based"))

    corpus_dir = Path(args.corpus) if args.corpus else Path("/tmp/independent-corpus-eval")
    truth_file = corpus_dir / "truth.json"
    if not truth_file.exists():
        generator.build_corpus(corpus_dir)
    specs = json.loads(truth_file.read_text(encoding="utf-8"))
    if args.only:
        wanted = set(args.only.split(","))
        specs = [s for s in specs if s["style"] in wanted]
    if args.heldout_only:
        specs = [s for s in specs if s.get("heldout")]
    if args.no_scans:
        specs = [s for s in specs if s["condition"] == "digital"]
    if args.limit:
        specs = specs[: args.limit]

    ocr = build_ocr_runner(settings)
    rows, failures = [], []
    agg = defaultdict(lambda: defaultdict(int))
    times = []

    def bump(keys, **inc):
        for k in keys:
            for name, v in inc.items():
                agg[k][name] += v

    examples: list[dict] = []
    for spec in specs:
        path = corpus_dir / spec["file"]
        keys = ["ALL", f"style:{spec['style']}", f"cond:{spec['condition']}"] + ([] if spec["condition"] == "digital" else ["cond:scan"])
        note = spec["note"]
        for tag in ("credit", "missing", "three invoices", "34 line items", "single invoice"):
            if tag in note:
                keys.append(f"kind:{tag}")
        if spec.get("heldout"):
            keys.append("HELDOUT")
        t0 = time.perf_counter()
        try:
            extractor = open_extractor(str(path), "pdf", settings, ocr)
            pages = []
            try:
                for pr in extractor.pages(set()):
                    kw = {"layout": getattr(pr, "layout", None)} if "layout" in SourcePage.__dataclass_fields__ else {}
                    pages.append(SourcePage(pr.page_number, pr.content, "failed" if pr.error else "done", pr.confidence, pr.method, **kw))
            finally:
                extractor.close()
            segs = segment_document("d", pages, False, settings)
            results = process_segments(segs, provider, settings)
            ok = True
        except Exception as exc:  # noqa: BLE001
            ok, results, pages = False, [], []
            failures.append({"file": spec["file"], "error": f"{type(exc).__name__}: {exc}", "trace": traceback.format_exc()[-600:]})
        elapsed = time.perf_counter() - t0
        times.append(elapsed)
        bump(keys, docs=1, ok=int(ok), seconds_x1000=int(elapsed * 1000), pages=spec["pages"])
        if not ok:
            bump(keys, invoices_true=len(spec["invoices"]))
            continue
        by_pages = {tuple(s.page_numbers): (s, r) for s, r in results}
        true_ranges = [tuple(range(t["page_start"], t["page_end"] + 1)) for t in spec["invoices"]]
        bump(keys, seg_doc_exact=int([tuple(s.page_numbers) for s, _ in results] == true_ranges), invoices_pred=len(results))
        for t, rng in zip(spec["invoices"], true_ranges):
            bump(keys, invoices_true=1, li_true=len(t["line_items"]))
            hit = by_pages.get(rng)
            if hit is None:
                bump(keys, seg_missed=1, invoices_wrong=1, invoices_wrong_unflagged=1)
                for name in FIELDS:
                    bump(keys, **{f"f_total:{name}": 1, "f_total": 1})
                continue
            seg, res = hit
            wrong = False
            for name in FIELDS:
                f = res.fields[name]
                pred = f.value.isoformat() if hasattr(f.value, "isoformat") else f.value
                truth = t["fields"][name]
                good = field_equal(name, pred, truth)
                bump(keys, **{f"f_total:{name}": 1, f"f_ok:{name}": int(good), "f_total": 1, "f_ok": int(good)})
                if not good:
                    wrong = True
                    if truth is None and pred is not None:
                        bump(keys, invented=1)
                    if len(examples) < 60:
                        examples.append({"file": spec["file"], "field": name, "predicted": str(pred), "truth": truth})
                if truth is None:
                    bump(keys, null_total=1, null_ok=int(pred is None))
            truth_items = [item_key(i["description"], i["quantity"], i["unit_price"], i["amount"]) for i in t["line_items"]]
            pred_items = [item_key(i.description, i.quantity, i.unit_price, i.amount) for i in res.line_items]
            remaining = list(pred_items)
            correct = 0
            for k in truth_items:
                if k in remaining:
                    remaining.remove(k)
                    correct += 1
            num_remaining = [k[1:] for k in pred_items]
            num_ok = 0
            for k in truth_items:
                if k[1:] in num_remaining:
                    num_remaining.remove(k[1:])
                    num_ok += 1
            items_exact = Counter(truth_items) == Counter(pred_items)  # Decimal('1.5') == Decimal('1.50'), so no string comparison
            bump(keys, li_pred=len(pred_items), li_ok=correct, li_numeric_ok=num_ok, items_exact=int(items_exact))
            if not items_exact and len(examples) < 60:
                missing = [k for k in truth_items if k not in pred_items][:2]
                extra = [k for k in pred_items if k not in truth_items][:2]
                examples.append({"file": spec["file"], "field": "line_items", "truth_not_found": [str(m) for m in missing], "predicted_not_in_truth": [str(e) for e in extra]})
            flagged = bool(res.review_reasons) or seg.uncertain
            err = wrong or not items_exact
            bump(keys, invoices_wrong=int(err), flagged=int(flagged), flagged_wrong=int(flagged and err), invoices_wrong_unflagged=int(err and not flagged),
                 invoices_exact=int(not err))
            conf = [p.ocr_confidence for p in pages if p.ocr_confidence is not None]
            if conf:
                agg[keys[0]]["ocr_conf_sum_x1000"] += int(1000 * statistics.mean(conf))
                agg[keys[0]]["ocr_conf_n"] += 1

    def pct(a, b):
        return round(100 * a / b, 1) if b else None

    summary = {}
    for key, v in agg.items():
        d = v["docs"]
        summary[key] = {
            "documents": d, "success_rate_pct": pct(v["ok"], d), "failed_documents": d - v["ok"],
            "invoices_true": v["invoices_true"], "invoices_predicted": v["invoices_pred"],
            "segmentation_invoice_recall_pct": pct(v["invoices_true"] - v["seg_missed"], v["invoices_true"]), "segmentation_doc_exact_pct": pct(v["seg_doc_exact"], d),
            "field_accuracy_pct": pct(v["f_ok"], v["f_total"]), "fields_scored": v["f_total"],
            "per_field_pct": {n: pct(v[f"f_ok:{n}"], v[f"f_total:{n}"]) for n in FIELDS},
            "null_fields_kept_null_pct": pct(v["null_ok"], v["null_total"]), "invented_values": v["invented"],
            "line_item_precision_pct": pct(v["li_ok"], v["li_pred"]), "line_item_recall_pct": pct(v["li_ok"], v["li_true"]),
            "line_item_numeric_recall_pct": pct(v["li_numeric_ok"], v["li_true"]), "line_items_true": v["li_true"],
            "invoices_exact_pct": pct(v["invoices_exact"], v["invoices_true"]),
            "invoices_flagged_for_review": v["flagged"], "invoices_with_error": v["invoices_wrong"], "erroneous_but_unflagged": v["invoices_wrong_unflagged"],
            "seconds_per_document_mean": round(v["seconds_x1000"] / 1000 / d, 2) if d else None, "pages": v["pages"],
            "seconds_per_page": round(v["seconds_x1000"] / 1000 / v["pages"], 3) if v["pages"] else None,
            "mean_ocr_confidence": round(v["ocr_conf_sum_x1000"] / v["ocr_conf_n"] / 1000, 3) if v["ocr_conf_n"] else None,
        }
    report = {
        "tag": args.tag, "provider": provider.name, "backend": str(backend), "python": platform.python_version(),
        "documents": len(specs), "total_seconds": round(sum(times), 1), "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "summary": summary, "failures": failures, "error_examples": examples,
        "note": "SYNTHETIC documents written by the same author as the extractor; independent in code/vocabulary, not authorship.",
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"m8_independent_eval_{args.tag}.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    (out / f"m8_independent_eval_{args.tag}.md").write_text(render_md(report), encoding="utf-8")
    a = summary["ALL"]
    print(f"[{args.tag}] {a['documents']} docs, success {a['success_rate_pct']}%, fields {a['field_accuracy_pct']}%, line-item P/R "
          f"{a['line_item_precision_pct']}/{a['line_item_recall_pct']}, invoices exact {a['invoices_exact_pct']}%, invented {a['invented_values']}, "
          f"unflagged errors {a['erroneous_but_unflagged']}, {a['seconds_per_document_mean']}s/doc")


def render_md(r: dict) -> str:
    s = r["summary"]
    lines = [f"# Independent evaluation: {r['tag']}", "",
             f"Provider `{r['provider']}`, Python {r['python']}, {r['documents']} documents, {r['total_seconds']} s total, peak RSS {r['peak_rss_mb']} MB.", "",
             f"**{r['note']}** Scores are strict: all fields of a line item must match; a null label requires a null prediction.", "",
             "| Group | Docs | Success | Seg. recall | Field acc. | Invented | Line-item P / R | Invoices exact | Flagged | Errors unflagged | s/page |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    order = ["ALL", "HELDOUT"] + sorted(k for k in s if k.startswith("cond:")) + sorted(k for k in s if k.startswith("kind:")) + sorted(k for k in s if k.startswith("style:"))
    for k in order:
        if k not in s:
            continue
        v = s[k]
        lines.append(f"| {k} | {v['documents']} | {v['success_rate_pct']}% | {v['segmentation_invoice_recall_pct']}% | {v['field_accuracy_pct']}% | {v['invented_values']} | "
                     f"{v['line_item_precision_pct']}% / {v['line_item_recall_pct']}% | {v['invoices_exact_pct']}% | {v['invoices_flagged_for_review']} | {v['erroneous_but_unflagged']} | {v['seconds_per_page']} |")
    lines += ["", "## Per-field accuracy (ALL)", "", "| Field | Accuracy |", "|---|---|"]
    lines += [f"| {n} | {p}% |" for n, p in s["ALL"]["per_field_pct"].items()]
    if r["failures"]:
        lines += ["", "## Documents that failed to process", ""] + [f"* `{f['file']}`: {f['error']}" for f in r["failures"]]
    lines += ["", "## First error examples", ""] + [f"* `{e['file']}` {e['field']}: " + (f"predicted {e['predicted']!r}, expected {e['truth']!r}" if "predicted" in e else f"not found {e['truth_not_found']}; extra {e['predicted_not_in_truth']}") for e in r["error_examples"][:25]]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
