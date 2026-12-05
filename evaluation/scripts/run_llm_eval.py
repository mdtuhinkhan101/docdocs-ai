#!/usr/bin/env python3
"""OPTIONAL local evaluation of the LLM extraction provider on the independent corpora. Run it yourself, with your own key.

    export LLM_PROVIDER=anthropic          # or openai / openai_compatible (see docs/EXTRACTION.md)
    export LLM_API_KEY=...                 # stays in your shell; never written to a file or a report
    export LLM_MODEL=...                   # the model id you want to test
    cd backend && python ../evaluation/scripts/run_llm_eval.py [--limit 20] [--only h_trade,h2_paren_currency]

It builds the same dev and held-out corpora as the rule-based evaluation (fixed seeds, so the documents are identical), runs
evaluation/independent/run_eval.py with --provider llm on each, and writes evaluation/reports/llm_eval_<model>_<corpus>.{json,md} next to the
rule-based reports so the two can be compared on the same documents.

Cost and privacy: every page of every document is sent to the provider you configured. Use --limit to cap the number of documents (the
default 20 keeps a run to a few dollars at most; the full corpora are ~220 documents). Nothing is measured, and no LLM claim is made, until you run this.
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser()
ap.add_argument("--limit", type=int, default=20, help="documents per corpus (0 = all)")
ap.add_argument("--only", default="", help="comma separated style names")
ap.add_argument("--no-scans", action="store_true", help="digital PDFs only (cheaper)")
args = ap.parse_args()

missing = [v for v in ("LLM_PROVIDER", "LLM_API_KEY", "LLM_MODEL") if not os.environ.get(v)]
if missing:
    print("NOT RUN: set " + ", ".join(missing) + " in your environment first (see the docstring). No key is read from any file.")
    sys.exit(2)

work = Path(tempfile.mkdtemp(prefix="llm-eval-"))
py = sys.executable
subprocess.run([py, str(ROOT / "evaluation/independent/generator.py"), str(work / "dev")], check=True)
subprocess.run([py, str(ROOT / "evaluation/independent/heldout_styles.py"), str(work / "heldout1")], check=True)
subprocess.run([py, str(ROOT / "evaluation/independent/heldout_styles.py"), str(work / "heldout2"), "--batch2"], check=True)
model = "".join(c if c.isalnum() else "-" for c in os.environ["LLM_MODEL"])
code = 0
for name in ("dev", "heldout1", "heldout2"):
    cmd = [py, str(ROOT / "evaluation/independent/run_eval.py"), "--provider", "llm", "--tag", f"llm_{model}_{name}", "--corpus", str(work / name)]
    if args.limit:
        cmd += ["--limit", str(args.limit)]
    if args.only:
        cmd += ["--only", args.only]
    if args.no_scans:
        cmd += ["--no-scans"]
    code |= subprocess.run(cmd, cwd=ROOT / "backend").returncode
sys.exit(code)
