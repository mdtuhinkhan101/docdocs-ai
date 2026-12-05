# Milestone 8 verification

All numbers come from runs in the build environment (Linux, Python 3.13 and 3.11, PostgreSQL 16 + pgvector, Redis). Everything is synthetic.

## What was verified
| Check | Result |
|---|---|
| Backend tests (unit + integration against real PostgreSQL/Redis) | 436 passed on Python 3.13 and on 3.11 |
| Frontend tests, typecheck, production build | 91 passed, `tsc` clean, `next build` succeeds |
| Independent extraction corpus, DEV layouts (tuned on) | 104 docs: fields 99.9 %, line items P/R 94.0/93.7, invoices exact 85.8 %; digital 100 % / scans 46.9 % exact |
| Same corpus, M7 code (baseline) | fields 83.0 %, line items P/R 43.7/34.3, invoices exact 0.0 % |
| Held-out batch 1, first measurement | fields 77.0 %, line items P/R 53.7/37.2, 0 % exact, 1 invented value |
| Held-out batch 2, first measurement (fresh layouts) | fields 80.8 %, line items P/R 63.6/46.8, 0 % exact, 1 invented value |
| 1000-page / 795-invoice pipeline run | no failures; 25-29 pages/s (the committed report `m8_pipeline_benchmark_m8.md` shows 39.3 s = 25.4 pages/s); peak memory about 435 MB; all fields and page ranges exact (synthetic, digital) |
| Database at that size | 39.7 MB, 10,356 line items, 2,232 embedding chunks; invoice list 21 ms, detail 6 ms, keyword search 187 ms, hybrid 213 ms (lexical stand-in) |
| Optional Bangla OCR | `eng+ben`: Bangla similarity 0.02 -> 0.45, English 1.00 -> 1.00 (8 lines) |

Reports: `evaluation/reports/m8_*`. Protocol and caveats: `evaluation/README.md`.

## NOT verified
* **The real all-MiniLM-L6-v2 model.** Not installable here. `evaluation/semantic/verify_semantic.py` must be run by you; until then no semantic, hybrid-quality or embedding-speed claim exists. The hashing provider is only a lexical stand-in used to time plumbing.
* **Any LLM extraction quality.** `evaluation/scripts/run_llm_eval.py` exists, needs your key, has not been run.
* Real-world invoice accuracy (no real invoices), scanned multi-page benchmark (the 1000-page run is digital), PaddleOCR, Docker, native Windows.

## Problems found and fixed during M8
* Evaluation set too easy: the M4 set scored 100 % while the independent corpus scored M7 at 83 % fields / 0 % exact. A harder corpus was written before tuning.
* Held-out layouts exposed the reliance on known labels; vocabulary broadened, then a second fresh batch measured. It did not generalise (80.8 %).
* PostgreSQL JIT made hybrid search 1.1 s; `jit=off` on the application connections brought it to about 0.2 s.
* Embeddings: one long text per invoice was cut at MiniLM's 256-token limit; now chunked.
* Totals rows leaking into line items ("Gross", "Duty") fixed in the table path and the text fallback.

## Known limitations carried forward
See `docs/EXTRACTION.md` (extraction), `docs/SEARCH.md` (search) and `docs/PROCESSING.md`. In particular: the frontend has no login (localhost only; the API key sits in the server-side proxy, so anyone who can reach the frontend can use the API), OCR'd scans lose accuracy on noisy pages, and wrong-but-unflagged extractions still occur (5-13 per corpus run).

## Final-phase note
The M8 held-out results above (77.0 % and 80.8 % field accuracy, 0 % fully exact invoices on both batches) were **not re-run, re-tuned or edited** in Milestone 9 or in the final phase. The final evaluation report quotes them unchanged.
