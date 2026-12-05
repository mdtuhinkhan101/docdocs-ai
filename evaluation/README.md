# Evaluation

Everything here is **synthetic**. No real invoices were available. Read each number as "how the code behaves on documents of this kind", never as accuracy on real-world invoices.

| Folder / script | What it measures | Report |
|---|---|---|
| `independent/` (`generator.py`, `heldout_styles.py`, `run_eval.py`) | Reading + extraction on a labelled corpus (8 DEV layouts, 9 HELD-OUT layouts in two batches), digital and scanned, strict scoring | `reports/m8_independent_eval_*.md` |
| `scripts/run_pipeline_benchmark.py` | One 1000-page, 795-invoice PDF through upload, extraction, validation, indexing and the database | `reports/m8_pipeline_benchmark_m8.md` |
| `scripts/run_robustness_eval.py` | Success/failure on 10 good and 12 deliberately bad files through the real API (new in the final phase) | `reports/final_robustness_eval.md` |
| `semantic/verify_semantic.py` | Real MiniLM keyword vs semantic vs hybrid (**run by you; not measured in the build environment**) | `reports/semantic_verification_*.md` |
| `scripts/run_llm_eval.py` | The LLM provider on the same corpora (**optional, needs your own key; not run**) | `reports/llm_eval_*.md` |
| `scripts/run_bangla_ocr_check.py` | Optional Bangla OCR vs English-only (8 synthetic lines) | `reports/m8_bangla_ocr_check.json` |
| `scripts/run_*_eval.py` (M3-M6) | OCR, invoice extraction, validation, search on the older, easier datasets | `reports/m3..m6_*` |

## Honesty protocol for the extraction evaluation
* The extractor was tuned against the **DEV** layouts, so DEV numbers are optimistic.
* The **HELD-OUT** layouts were written after the extractor was frozen. Their first measurement is reported unchanged (`m8_independent_eval_m8_heldout_first`, `..._heldout2_first`).
* After batch 1 revealed missing vocabulary, the vocabulary was broadened and batch 1 re-measured (`..._heldout1_after_tuning`; labelled as tuned). Batch 2 was written after that and measured once, untouched.
* The corpora are drawn by one program written by the same author as the extractor. They are independent in code and vocabulary, not in authorship, and they all come from a table-drawing program, which real documents do not.
* The older M4 dataset scored 100 %; the independent corpus scored M7 at 83.0 % fields and 0 % exact invoices, which is why the M4 numbers should not be quoted as accuracy.
* A "wrong but not flagged" count is the number of invoices with an extraction error that the review rules did not flag, the number that matters for trust.

Regenerate: `python evaluation/independent/generator.py /tmp/ind` and `python evaluation/independent/heldout_styles.py /tmp/held [--batch2]` (fixed seeds), then
`cd backend && python ../evaluation/independent/run_eval.py --tag mytag --corpus /tmp/ind`. `--backend PATH` scores another checkout of the code (a git worktree) on the same documents.
