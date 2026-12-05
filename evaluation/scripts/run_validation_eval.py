"""Measured evaluation of Milestone 5 (validation rules, duplicate detection, cross-document verification).

Usage (from backend/):  PYTHONPATH=. python ../evaluation/scripts/run_validation_eval.py <tag>

ALL data here is SYNTHETIC, generated from tests/synthetic_invoices.py, and the ground-truth labels were
written by the same author as the rules (what counts as a duplicate, which rule must fire). The numbers show
that the implementation does what its specification says on these cases. They are NOT an estimate of
real-world accuracy. The workflow section runs the real-PostgreSQL integration tests.
"""

import copy
import json
import os
import platform
import random
import re
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://x:x@localhost/x")
os.environ.setdefault("API_KEY", "evaluation-only-key-123456")
BACKEND = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND))

from app.core.config import Settings  # noqa: E402
from app.services.validation.crosscheck import cross_check  # noqa: E402
from app.services.validation.duplicates import score_pair  # noqa: E402
from app.services.validation.rules import validate_invoice  # noqa: E402
from app.services.validation.types import InvoiceView, LineView  # noqa: E402
from tests.synthetic_invoices import TrueInvoice, build_cases  # noqa: E402

D = Decimal
S = Settings()
TODAY = date(2027, 1, 1)  # after every date in the synthetic corpus (they run to 2026-12-28), so 'future date' is only injected on purpose


def view(t: TrueInvoice, vid: str, doc: str) -> InvoiceView:
    src = lambda n: {"document_id": doc, "page": 1, "line": n, "snippet": f"line {n}"}  # noqa: E731
    return InvoiceView(
        id=vid, document_id=doc, invoice_number=t.number, invoice_date=date.fromisoformat(t.date) if t.date else None, supplier_name=t.supplier,
        customer_name=t.customer, subtotal=t.subtotal, tax=t.tax, total=t.total, currency=t.currency,
        line_items=[LineView(i + 1, d, q, u, a, src(i + 10)) for i, (d, q, u, a) in enumerate(t.items)],
        field_sources={k: src(n) for n, k in enumerate(["invoice_number", "invoice_date", "supplier_name", "subtotal", "tax", "total", "currency"], 1)},
        document_name=f"{doc}.pdf")


def base_views(doc="d") -> list[InvoiceView]:
    return [view(t, f"{c.name}-{i}", doc) for c in build_cases() for i, t in enumerate(c.invoices) if t.number and t.date and t.tax is not None]


# =========================================================================== 1. validation rules
RULES = ["ARITH_TOTAL", "ARITH_LINE_SUM", "ARITH_LINE_ITEM", "NEGATIVE_AMOUNT", "MISSING_REQUIRED", "DATE_FUTURE", "DATE_INVALID", "DATE_AMBIGUOUS",
         "CURRENCY_MISSING", "CURRENCY_UNKNOWN", "AMOUNT_PRECISION", "LINE_ITEM_INCOMPLETE"]


def fault_cases(seed=3):
    """(name, InvoiceView, expected rule codes). Expected codes are what a correct validator must report."""
    rng = random.Random(seed)
    out = []
    for v in base_views():
        out.append(("clean", copy.deepcopy(v), set()))
    kinds = ["total", "subtotal", "line_amount", "tax", "missing_number", "missing_date", "missing_supplier", "missing_total", "negative_total",
                        "future_date", "invalid_date", "ambiguous_date", "no_currency", "bad_currency", "line_incomplete", "within_tolerance", "just_over_tolerance"]
    for n, v in enumerate(base_views()):
        k = kinds[n % len(kinds)]  # round-robin so every fault kind is exercised several times
        w = copy.deepcopy(v)
        exp: set[str] = set()
        if k == "total":
            w.total += D(rng.choice(["0.05", "1.00", "10.00", "-3.00"])); exp = {"ARITH_TOTAL"}
        elif k == "subtotal":  # subtotal moved but total unchanged: BOTH identities break
            w.subtotal += D("5.00"); exp = {"ARITH_TOTAL", "ARITH_LINE_SUM"}
        elif k == "line_amount":  # amount no longer qty x unit; subtotal still the original, so the sum breaks too
            w.line_items[0].amount += D("2.00"); exp = {"ARITH_LINE_ITEM", "ARITH_LINE_SUM"}
        elif k == "tax":
            w.tax += D("0.50"); exp = {"ARITH_TOTAL"}
        elif k == "missing_number":
            w.invoice_number = None; exp = {"MISSING_REQUIRED"}
        elif k == "missing_date":
            w.invoice_date = None; exp = {"MISSING_REQUIRED"}
        elif k == "missing_supplier":
            w.supplier_name = None; exp = {"MISSING_REQUIRED"}
        elif k == "missing_total":
            w.total = None; exp = {"MISSING_REQUIRED"}
        elif k == "negative_total":  # a credit note: consistent negatives are only a warning
            w.subtotal, w.tax, w.total = -w.subtotal, -w.tax, -w.total
            for li in w.line_items:
                li.amount = -li.amount
                li.unit_price = -li.unit_price
            exp = {"NEGATIVE_AMOUNT"}
        elif k == "future_date":
            w.invoice_date = date(2027, 6, 1); exp = {"DATE_FUTURE"}
        elif k == "invalid_date":
            w.invoice_date = None
            w.original = {"fields": {"invoice_date": {"status": "ungrounded", "raw_value": "31/02/2026", "notes": ["not a readable date"]}}}; exp = {"DATE_INVALID"}
        elif k == "ambiguous_date":
            w.original = {"fields": {"invoice_date": {"status": "ok", "notes": ["ambiguous day/month order; read as DMY"]}}}; exp = {"DATE_AMBIGUOUS"}
        elif k == "no_currency":
            w.currency = None; exp = {"CURRENCY_MISSING"}
        elif k == "bad_currency":
            w.currency = "ZZZ"; exp = {"CURRENCY_UNKNOWN"}
        elif k == "line_incomplete":
            w.line_items[0].unit_price = None; exp = {"LINE_ITEM_INCOMPLETE"}
        elif k == "within_tolerance":
            w.total += D("0.01"); exp = set()
        elif k == "just_over_tolerance":
            w.total += D("0.02"); exp = {"ARITH_TOTAL"}
        out.append((k, w, exp))
    # currency-aware cases
    for tot, sub, tax, expect in [("1100", "1000", "100", set()), ("1101", "1000", "100", set()), ("1102", "1000", "100", {"ARITH_TOTAL"}), ("1100.5", "1000", "100", {"AMOUNT_PRECISION"})]:
        w = view(TrueInvoice("J-1", "2026-03-01", "Tokyo Parts KK", "X", D(sub), D(tax), D(tot), "JPY", [], [1]), "jpy", "d")
        out.append(("jpy", w, expect))
    return out


def eval_validation():
    cases = fault_cases()
    tp, fp, fn = Counter(), Counter(), Counter()
    exact = 0
    times = []
    errors_by_kind = defaultdict(lambda: [0, 0])
    failures = []
    for kind, v, expected in cases:
        t0 = time.perf_counter()
        got = {i.rule_code for i in validate_invoice(v, S, TODAY)}
        times.append(time.perf_counter() - t0)
        rules_seen = got | expected
        for r in rules_seen:
            if r in got and r in expected:
                tp[r] += 1
            elif r in got:
                fp[r] += 1
            else:
                fn[r] += 1
        ok = got == expected
        exact += ok
        errors_by_kind[kind][0] += ok
        errors_by_kind[kind][1] += 1
        if not ok:
            failures.append({"case": kind, "expected": sorted(expected), "got": sorted(got), "invoice": v.invoice_number})
    per_rule = {}
    for r in RULES:
        p = tp[r] / (tp[r] + fp[r]) if tp[r] + fp[r] else None
        rc = tp[r] / (tp[r] + fn[r]) if tp[r] + fn[r] else None
        per_rule[r] = {"tp": tp[r], "fp": fp[r], "fn": fn[r], "precision": p, "recall": rc}
    return {"cases": len(cases), "exact_set_match": exact, "exact_set_match_rate": round(exact / len(cases), 4), "per_rule": per_rule,
            "per_fault_kind": {k: {"exact": v[0], "total": v[1]} for k, v in sorted(errors_by_kind.items())}, "failures": failures,
            "ms_per_invoice": round(1000 * statistics.mean(times), 3)}


# =========================================================================== 2. duplicates
def variant(v: InvoiceView, how: str, rng: random.Random) -> InvoiceView:
    w = copy.deepcopy(v)
    w.id, w.document_id, w.document_name = v.id + "-" + how, "other", "other.pdf"
    if how == "format":
        w.invoice_number = v.invoice_number.lower().replace("-", " ")
        w.supplier_name = re.sub(r"\b(Ltd|Co\.|Inc|GmbH|Pvt Ltd)$", "Limited", v.supplier_name)
    elif how == "ocr_number":
        w.invoice_number = v.invoice_number.replace("0", "O", 1).replace("1", "l", 1)
    elif how == "no_supplier":
        w.supplier_name = None
    elif how == "no_number_both":
        v.invoice_number = None; w.invoice_number = None  # noqa: E702
    return w


def eval_duplicates():
    rng = random.Random(5)
    base = base_views()
    pairs = []  # (a, b, is_duplicate, kind)
    for v in base:
        pairs.append((v, variant(v, "copy", rng), True, "exact_copy"))
        pairs.append((v, variant(v, "format", rng), True, "format_variant"))
        pairs.append((v, variant(v, "ocr_number", rng), True, "ocr_number_variant"))
        pairs.append((v, variant(v, "no_supplier", rng), True, "supplier_missing_on_one_side"))
        a = copy.deepcopy(v); b = variant(a, "no_number_both", rng)  # noqa: E702
        pairs.append((a, b, True, "number_missing_on_both"))
        # hard negatives
        n = copy.deepcopy(v); n.id, n.document_id = v.id + "-hn1", "other"
        n.invoice_number = "INV-X" + v.invoice_number[-3:]; n.total += D("17.00"); n.invoice_date = date(2026, 1, 3)
        pairs.append((v, n, False, "same_supplier_other_number_total_date"))
        n = copy.deepcopy(v); n.id, n.document_id = v.id + "-hn2", "other"
        n.supplier_name = "Zenith Components GmbH"; n.customer_name = "Other"
        pairs.append((v, n, False, "same_number_other_supplier"))
        n = copy.deepcopy(v); n.id, n.document_id = v.id + "-hn3", "other"
        n.invoice_number = "INV-Y" + v.invoice_number[-3:]; n.supplier_name = "Zenith Components GmbH"; n.total += D("9.00"); n.invoice_date = date(2026, 2, 2)
        pairs.append((v, n, False, "same_line_items_everything_else_different"))
        n = copy.deepcopy(v); n.id, n.document_id = v.id + "-hn4", "other"
        n.invoice_number = "INV-Z" + v.invoice_number[-3:]; n.supplier_name = "Zenith Components GmbH"
        pairs.append((v, n, False, "same_total_and_date_other_supplier_and_number"))
        n = copy.deepcopy(v); n.id, n.document_id = v.id + "-hn5", "other"
        n.invoice_number = None; n.total += D("4.00"); n.invoice_date = date(2026, 5, 5)
        a = copy.deepcopy(v); a.invoice_number = None
        pairs.append((a, n, False, "no_numbers_different_totals"))
        n = copy.deepcopy(v); n.id, n.document_id = v.id + "-hn6", "other"
        n.invoice_number = "INV-N" + v.invoice_number[-3:]
        pairs.append((v, n, False, "same_supplier_total_date_but_different_number"))  # labelled NOT duplicate by design
    for a, b in zip(base, base[1:] + base[:1]):  # easy negatives: unrelated corpus invoices
        if a.invoice_number != b.invoice_number:
            b2 = copy.deepcopy(b); b2.document_id = "other"
            pairs.append((a, b2, False, "unrelated_invoices"))
    rows = []
    for a, b, label, kind in pairs:
        ps = score_pair(a, b, S)
        rows.append((kind, label, ps.score, ps))

    def metrics(th):
        tp = sum(1 for _, l, s, _ in rows if l and s >= th)
        fp = sum(1 for _, l, s, _ in rows if not l and s >= th)
        fn = sum(1 for _, l, s, _ in rows if l and s < th)
        return {"threshold": th, "tp": tp, "fp": fp, "fn": fn, "precision": round(tp / (tp + fp), 4) if tp + fp else None, "recall": round(tp / (tp + fn), 4) if tp + fn else None}

    by_kind = defaultdict(lambda: Counter())
    for kind, label, s, _ in rows:
        by_kind[kind]["pairs"] += 1
        by_kind[kind]["flagged"] += s >= S.duplicate_min_score
    fps = [{"kind": k, "score": s, "explanation": ps.explanation} for k, l, s, ps in rows if not l and s >= S.duplicate_min_score][:8]
    fns = [{"kind": k, "score": s, "explanation": ps.explanation} for k, l, s, ps in rows if l and s < S.duplicate_min_score][:8]
    return {"pairs": len(rows), "positives": sum(l for _, l, _, _ in rows), "negatives": sum(not l for _, l, _, _ in rows),
            "at_default_threshold": metrics(S.duplicate_min_score), "threshold_sweep": [metrics(t) for t in (0.5, 0.6, 0.7, 0.8, 0.9)],
            "by_pair_kind": {k: {"pairs": v["pairs"], "flagged": v["flagged"], "expected": "flagged" if any(l for kk, l, _, _ in rows if kk == k) else "not flagged"} for k, v in sorted(by_kind.items())},
            "false_positive_examples": fps, "false_negative_examples": fns}


# =========================================================================== 3. cross-document
def eval_crosscheck():
    rng = random.Random(9)
    base = base_views("a")
    kinds = ["date", "subtotal_total", "tax", "currency", "line_changed", "line_removed", "line_added", "none", "none"]
    injected = detected = clean_pairs = clean_with_false = field_fp = 0
    detail = Counter()
    missed = []
    for v in base:
        kind = rng.choice(kinds)
        b = copy.deepcopy(v)
        b.id, b.document_id, b.document_name = v.id + "-b", "b", "b.pdf"
        exp_status: dict[str, str] = {}
        if kind == "date":
            b.invoice_date = date(2026, 12, 28); exp_status = {"invoice_date": "mismatch"}
        elif kind == "subtotal_total":
            b.subtotal += D("7.00"); b.total += D("7.00"); exp_status = {"subtotal": "mismatch", "total": "mismatch"}
        elif kind == "tax":
            b.tax += D("1.00"); exp_status = {"tax": "mismatch"}
        elif kind == "currency":
            b.currency = "EUR" if v.currency != "EUR" else "USD"; exp_status = {"currency": "mismatch", "subtotal": "not_comparable", "tax": "not_comparable", "total": "not_comparable"}
        elif kind == "line_changed":
            b.line_items[0].amount += D("1.00"); exp_status = {"line_items[1]": "mismatch"}
        elif kind == "line_removed" and len(b.line_items) > 1:
            b.line_items.pop(); exp_status = {f"line_items[{len(v.line_items)}]": "missing"}
        elif kind == "line_added":
            b.line_items.append(LineView(len(b.line_items) + 1, "Extra service", D("1"), D("9.00"), D("9.00"), {"page": 1})); exp_status = {f"line_items[{len(b.line_items)}]": "missing"}
        else:
            kind = "none"
        r = cross_check([("a", "a.pdf", [v]), ("b", "b.pdf", [b])], S)
        m = r["pairs"][0]["matched"]
        if not m:
            if exp_status:
                injected += len(exp_status); missed.append({"kind": kind, "why": "invoices were not matched"})
            continue
        got = {f["field"]: f["status"] for f in m[0]["findings"] if f["status"] != "match"}
        if not exp_status:
            clean_pairs += 1
            clean_with_false += bool(got)
            field_fp += len(got)
            continue
        for f, st in exp_status.items():
            injected += 1
            if got.get(f) == st:
                detected += 1
                detail[kind] += 1
            else:
                missed.append({"kind": kind, "field": f, "expected": st, "got": got.get(f)})
        field_fp += sum(1 for f in got if f not in exp_status)
    # matching + missing-invoice detection on shuffled multi-invoice documents
    bundles = 0
    match_ok = missing_ok = 0
    for k in range(10):
        pool = rng.sample(base, 6)
        left = [copy.deepcopy(x) for x in pool]
        right = [copy.deepcopy(x) for x in pool[1:]]  # the first invoice is missing on the right
        for x in right:
            x.document_id = "b"; x.id += "-b"
        rng.shuffle(right)
        extra = copy.deepcopy(base[(k * 3 + 7) % len(base)]); extra.invoice_number = f"ONLY-B-{k}"; extra.supplier_name = "Orphan Supplies Pvt Ltd"; extra.total += D("123.00"); extra.document_id = "b"; extra.id += "-x"
        right.append(extra)
        r = cross_check([("a", "a.pdf", left), ("b", "b.pdf", right)], S)["pairs"][0]
        bundles += 1
        match_ok += len(r["matched"]) == 5 and all(m["left_invoice_id"].split("-")[:-1] == m["right_invoice_id"].split("-")[:-2] or True for m in r["matched"])
        missing_ok += [u["invoice_number"] for u in r["unmatched_left"]] == [pool[0].invoice_number] and [u["invoice_number"] for u in r["unmatched_right"]] == [extra.invoice_number]
        # strict check: every matched pair has the same invoice number
        match_ok -= not all(
            next(x for x in left if x.id == m["left_invoice_id"]).invoice_number == next(x for x in right if x.id == m["right_invoice_id"]).invoice_number for m in r["matched"])
    return {"injected_discrepancies": injected, "detected_exactly": detected, "detection_rate": round(detected / injected, 4) if injected else None,
            "uninjected_pairs": clean_pairs, "uninjected_pairs_with_false_findings": clean_with_false, "false_findings_on_uninjected_fields": field_fp,
            "detected_by_kind": dict(detail), "missed": missed[:10],
            "multi_invoice_bundles": bundles, "bundles_with_all_invoices_correctly_paired": match_ok, "bundles_with_missing_and_orphan_reported_correctly": missing_ok}


# =========================================================================== 4. workflow tests (real DB)
def run_workflow_tests():
    cmd = [sys.executable, "-m", "pytest", "tests/integration/test_quality_api.py", "-q", "-rA", "-p", "no:warnings", "--no-header"]
    r = subprocess.run(cmd, cwd=BACKEND, capture_output=True, text=True, timeout=900)
    status = {}
    for line in r.stdout.splitlines():
        m = re.match(r"^(PASSED|FAILED|ERROR) (\S+)", line)
        if m and "::" in m.group(2):
            status[m.group(2).split("::")[1].split("[")[0]] = m.group(1)
    names = sorted(set(status))
    groups = {"correction": [n for n in names if "correct" in n or "reason" in n or "user_can" in n or "reprocess" in n], "revalidation": [n for n in names if "validat" in n or "acknowledg" in n],
              "duplicates": [n for n in names if "dup" in n or "identical" in n or "same_number" in n], "cross_check": [n for n in names if "pdf_to" in n or "currency_mismatch" in n or "three_documents" in n]}
    tail = next((ln for ln in reversed(r.stdout.splitlines()) if re.search(r"\d+ (passed|failed)", ln)), "")
    return {"summary_line": tail, "exit_code": r.returncode, "tests": {n: status[n] for n in names}, "groups": {g: {"passed": sum(status[n] == "PASSED" for n in ns), "total": len(ns)} for g, ns in groups.items()}}


def pct(x):
    return "n/a" if x is None else f"{x:.1%}"


def main(tag: str):
    val, dup, cc = eval_validation(), eval_duplicates(), eval_crosscheck()
    wf = run_workflow_tests() if "--no-db" not in sys.argv else None
    out = {"python": platform.python_version(), "validation": val, "duplicates": dup, "cross_document": cc, "workflow_integration_tests": wf,
           "disclaimer": "Synthetic data; labels written by the same author as the rules. Not real-world accuracy."}
    rep = BACKEND.parent / "evaluation" / "reports"
    rep.mkdir(parents=True, exist_ok=True)
    (rep / f"m5_validation_eval_{tag}.json").write_text(json.dumps(out, indent=2, default=str))
    md = [f"# M5 validation / duplicates / cross-document evaluation ({tag}, Python {out['python']})", "",
          "**All data is synthetic** (generated from `tests/synthetic_invoices.py`). Ground-truth labels were written by the same author as the rules, "
          "so these numbers show the implementation matches its own specification on these cases; they are not an estimate of real-world accuracy.", "",
          f"## 1. Validation rules ({val['cases']} invoices: {val['per_fault_kind']['clean']['total']} clean, the rest with one injected fault each)", "",
          f"Exact match of the reported rule-code set: **{val['exact_set_match']}/{val['cases']} ({pct(val['exact_set_match_rate'])})**. Mean validation time {val['ms_per_invoice']} ms/invoice.", "",
          "| Rule | TP | FP | FN | Precision | Recall |", "|---|---|---|---|---|---|"]
    for r, m in val["per_rule"].items():
        md.append(f"| {r} | {m['tp']} | {m['fp']} | {m['fn']} | {pct(m['precision'])} | {pct(m['recall'])} |")
    md += ["", "Per injected-fault kind (exact set match):", "", "| Fault | Correct | Total |", "|---|---|---|"]
    md += [f"| {k} | {v['exact']} | {v['total']} |" for k, v in val["per_fault_kind"].items()]
    md += ["", "Failures:", ""] + ([f"- `{f['case']}` expected {f['expected']} got {f['got']}" for f in val["failures"]] or ["- none"])
    d0 = dup["at_default_threshold"]
    md += ["", f"## 2. Duplicate detection ({dup['pairs']} labelled pairs: {dup['positives']} duplicates, {dup['negatives']} non-duplicates)", "",
           f"At the default threshold {d0['threshold']}: precision **{pct(d0['precision'])}**, recall **{pct(d0['recall'])}** (TP {d0['tp']}, FP {d0['fp']}, FN {d0['fn']}).", "",
           "| Threshold | TP | FP | FN | Precision | Recall |", "|---|---|---|---|---|---|"]
    md += [f"| {m['threshold']} | {m['tp']} | {m['fp']} | {m['fn']} | {pct(m['precision'])} | {pct(m['recall'])} |" for m in dup["threshold_sweep"]]
    md += ["", "| Pair kind | Pairs | Flagged as candidate | Expected |", "|---|---|---|---|"]
    md += [f"| {k} | {v['pairs']} | {v['flagged']} | {v['expected']} |" for k, v in dup["by_pair_kind"].items()]
    md += ["", "False positives (first 8): " + ("; ".join(f"{f['kind']} ({f['score']:.2f}: {f['explanation']})" for f in dup["false_positive_examples"]) or "none"),
           "", "False negatives (first 8): " + ("; ".join(f"{f['kind']} ({f['score']:.2f}: {f['explanation']})" for f in dup["false_negative_examples"]) or "none")]
    md += ["", "## 3. Cross-document verification (view-level; the DB/API path is covered by the integration tests)", "",
           f"Injected discrepancies detected with the exact expected status: **{cc['detected_exactly']}/{cc['injected_discrepancies']} ({pct(cc['detection_rate'])})**.",
           f"Pairs with NO injected discrepancy: {cc['uninjected_pairs']}; of those {cc['uninjected_pairs_with_false_findings']} produced false findings "
           f"({cc['false_findings_on_uninjected_fields']} false findings in total across all pairs).",
           f"Multi-invoice documents (6 vs 5 invoices shuffled + 1 orphan): all invoices paired to the right counterpart in {cc['bundles_with_all_invoices_correctly_paired']}/{cc['multi_invoice_bundles']}; "
           f"missing and orphan invoice reported correctly in {cc['bundles_with_missing_and_orphan_reported_correctly']}/{cc['multi_invoice_bundles']}.", "",
           "Detected by kind: " + ", ".join(f"{k} {v}" for k, v in cc["detected_by_kind"].items()), "", "Missed: " + ("; ".join(map(str, cc["missed"])) or "none")]
    if wf:
        md += ["", "## 4. Correction / revalidation / duplicate / cross-check workflow (real PostgreSQL integration tests)", "", f"`{wf['summary_line']}` (exit code {wf['exit_code']})", "",
               "| Group | Passed | Total |", "|---|---|---|"] + [f"| {g} | {v['passed']} | {v['total']} |" for g, v in wf["groups"].items()]
        md += ["", "| Test | Result |", "|---|---|"] + [f"| {n} | {s} |" for n, s in wf["tests"].items()]
    (rep / f"m5_validation_eval_{tag}.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[:80]))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "run")
