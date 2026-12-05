# Final verification (final phase, 2026-12-03)

Run in the build environment (Linux, PostgreSQL 16 + pgvector, Redis 7, Node 22, Chrome, Tesseract 5.3.4). All data is synthetic.

## Tests
| Check | Result |
|---|---|
| Backend, Python 3.13, full suite (real PostgreSQL and Redis; includes migrations, API integration, worker/retry/crash-recovery with real processes, security and upload hardening) | **474 passed** (run twice more, once with coverage: 474 passed each time) |
| Backend, Python 3.11, full suite | **474 passed** |
| Backend line coverage (`pytest --cov=app`, Python 3.13) | **92.5 %** (5,175 of 5,593 statements) |
| Frontend (vitest) | **96 passed** (5 files) |
| Frontend coverage | statements 84.4 % (801/949), branches 78.4 % (1050/1339), functions 73.9 % (272/368) |
| TypeScript (`tsc --noEmit`, strict) | clean |
| Frontend production build (`next build`) | succeeded |
| Database migrations | `alembic upgrade head` from an empty database applied 0001 to 0007 cleanly; generated schema identical to `docs/DATABASE.md` |
| Live UI flows against the real stack (`frontend/e2e/live_e2e.py`, real Chrome, 31 checks: dashboard, documents, upload with validation feedback, detail, invoice review, correction with reason and history, validation, duplicates, PDF-Excel cross-check, keyword search, semantic 503 handling, health page, tablet layout, API key never reaches the browser) | **31 passed, 0 failed** |
| Robustness evaluation (22 synthetic good and bad files through the real API) | 10/10 good files processed; 12/12 bad files refused or failed cleanly; 0 API errors; 0 stuck (`evaluation/reports/final_robustness_eval.md`) |

## Two harness problems found and fixed (not application bugs)
* The live end-to-end script used Playwright's `wait_for_function`, which evaluates a string with `eval()`; the production Content-Security-Policy correctly blocks that. The script now waits on visible text. (This confirms the CSP is enforced in the real build.)
* A read of the correction-history list raced the page load; the script now waits for it.

## Security audit (re-run 2026-12-03)
`pip-audit` on `requirements.txt` + `requirements-semantic.txt` (102 packages), `requirements-dev.txt` (61), the installed environment (94): no known vulnerabilities. `npm audit` (215 packages incl. dev): 0. `bandit -r app` (7,147 lines): 0 findings. Raw output: `docs/audits/final-*.json`. Method limits are stated in `docs/SECURITY.md`.

## Held-out evaluation
Not re-run and not modified: Batch 1 77.0 % and Batch 2 80.8 % field accuracy, 0 % fully exact invoices on both. See `docs/FINAL_EVALUATION_REPORT.md`.

## Docker
**Not verified.** The image registries still answer `403 Forbidden (agent proxy: no rule or network setting allows this host)`, so no image could be built and `docker compose up` was never run. Details and what was checked instead (compose syntax, each health-check command natively): `docs/DEPLOYMENT.md`.

## Still unverified
Real all-MiniLM-L6-v2 semantic search, any real LLM extraction, PaddleOCR, native Windows, real-world invoices, a scanned 1000-page file, load at thousands of documents per day.

## Clean-extraction check of the final ZIP

The final ZIP was extracted into an empty directory and installed as the README describes: new venv, `pip install -r requirements-dev.txt`, `.env` copied from `.env.example`, a fresh empty database, `alembic upgrade head` (0001 to 0007), API and worker started, `/health` OK, upload accepted and processed, keyword search and dashboard answered, `npm ci`, `npm run build`, `npm start`, frontend proxy health OK, CSP header present, and `scripts/seed_demo_data.py` finished (7 documents: 3 completed, 3 needs_review, 1 failed, as designed). The extracted tree had a clean `git status`, the full Git history, the MP4 in `docs/video/`, and no node_modules, .venv, caches, dump files or secrets. A comparison of the settings class with `.env.example` found 23 undocumented tuning settings; they are now listed there.
