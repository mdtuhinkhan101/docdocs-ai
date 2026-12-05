# AI prompts (summaries)

The prompts below are **summaries written by the Claude agent from the instructions the owner gave it in the working session**. The verbatim milestone instructions are long (each one a page or more) and are kept in the owner's chat history, not in this repository. Nothing here is invented to look good: items that were not in the session are not listed. **ChatGPT prompts are not included because they never reached the Claude session; the owner should append them.**

## Standing instructions given at the start
* Build the Care Guide BD AI Engineer assessment ("AI-Powered Document Intelligence System") as the product "DocDocs AI"; stack FastAPI, SQLAlchemy, Alembic, PostgreSQL + pgvector, Redis/RQ, Next.js; Python 3.11 compatible; works in WSL2.
* Work in milestones; for each: explain the objective, inspect existing code first, implement only the approved scope, run backend, frontend and integration tests, report actual results, failures and limitations, update documentation, deliver a ZIP and a Git commit hash, then **wait for approval**.
* Never fabricate metrics; separate synthetic from real results; no fake integrations; no deployment; API keys only in environment variables; do not weaken tests to make them pass.
* Short status messages while working.

## Milestone prompts (summaries; written from the milestone titles and the approved reports, so detail for the early milestones may be incomplete)
| Milestone | What the owner asked for |
|---|---|
| 1 | Architecture, database schema, API plan, risks and a realistic schedule to the deadline; no code yet |
| 2 | Backend foundation: config, database, migrations, upload endpoint with validation, tests |
| 3 | Text extraction for digital PDFs, OCR for scans/images, spreadsheet and CSV parsing, multi-page and corrupted-file handling, evaluation of OCR |
| 4 | Invoice segmentation (several invoices per document) and field extraction with grounding, an optional LLM provider with fallback, evaluation |
| 5 | Validation rules, duplicate detection, PDF-PDF and PDF-Excel cross-verification, manual corrections with audit trail |
| 6 | REST API completion, background processing with retry and crash recovery, keyword and semantic search |
| 7 | Next.js dashboard against the real API: upload, documents, invoices, review, corrections, duplicates, cross-checks, search, settings; no mock data; light enterprise design |
| 8 | Table-aware extraction, an independent labelled evaluation with held-out layouts, chunked and hybrid search, a 1000-page benchmark, optional Bangla OCR |
| 9 | Rate limiting with 429 tests, zip/XML/image-bomb protection, frontend security headers, frontend Dockerfile and compose health checks, dependency audit, coverage, failure-scenario matrix, architecture/database/deployment docs; no frontend login; keep the localhost-only warning; do not claim Docker verified unless built and run |
| Final | Re-audit against the original PDF, final QA, an actual recorded walkthrough MP4 with narration and captions, this disclosure, a final evaluation report, a final ZIP |

## Review-driven corrections (examples from the session)
* After M8 the owner asked that the **held-out results be preserved exactly** and not presented as independent after tuning.
* In M9 the owner asked for tests that prove 429 behaviour, no removal of existing tests, and honesty about Docker.
* In the final phase the owner required the original PDF to be re-audited word for word; that found the missing success/failure-rate measurement on bad input, which was then added (`evaluation/scripts/run_robustness_eval.py`).

## Debugging prompts that mattered (agent-side)
The agent diagnosed these from test output and measurements rather than from a prompt: a 500 error in the header middleware on `/docs` (found by two failing tests), PostgreSQL JIT adding about 0.9 s to hybrid search (found with `EXPLAIN ANALYZE`), a misleading benchmark row, and an over-strict image check that rejected stub test images.
