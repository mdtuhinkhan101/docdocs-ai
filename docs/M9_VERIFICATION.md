# Milestone 9 verification

Everything here was run in the build environment (Linux, PostgreSQL 16 + pgvector, Redis, Node 22). Nothing from the M8 held-out evaluation was re-run or tuned in M9: the reported **77.0 % and 80.8 % held-out field accuracy and 0 % fully exact invoices stand exactly as reported** in `evaluation/reports/`.

## Tests
| Suite | Result |
|---|---|
| Backend, Python 3.13 (full suite, real PostgreSQL and Redis) | 474 passed |
| Backend, Python 3.11 (full suite) | 474 passed |
| Frontend (vitest) | 96 passed (5 files) |
| Frontend typecheck (`tsc --noEmit`) | clean |
| Frontend production build | succeeded |

M8 had 436 backend tests; M9 added 38 (rate limiting 12, upload security 4, upload hardening 17, worker health 5). No existing test was removed or weakened. M8 features (table-aware extraction, chunked/hybrid search, benchmark paths) are covered by the same suite, which passes unchanged.

**A bug found by the tests:** the first full coverage run showed 2 failures (471 passed). My new header middleware crashed with HTTP 500 on `/docs` and `/openapi.json` (`MutableHeaders` has no `pop`). Fixed, and a regression test added (`test_swagger_pages_keep_working_and_are_not_forced_to_no_store`).

## Coverage
* Backend (`pytest --cov=app`, 5,592 statements): **92.5 % line coverage**. Lowest: `workers/run.py` 0 % (process entry point, exercised only by the real-process end-to-end tests that do not count toward coverage), `ocr/paddle_engine.py` 44 % (PaddleOCR never ran), old migrations 64-84 % (only upgrade paths run), `search/indexing.py` 67 %.
* Frontend (vitest v8): statements 84.4 %, branches 78.4 %, functions 73.9 %, lines 87.0 %. Uncovered: thin page wrappers (`error.tsx`, `layout.tsx`, `not-found.tsx` and a few pages).
* Coverage shows lines that ran, not that the assertions are strong.

## Security audits
See `SECURITY.md` and `docs/audits/`: `pip-audit` and `npm audit` found no known vulnerabilities; `bandit` 3 low findings fixed, 0 remaining.

## Docker
Not verified: image pulls are blocked in the build environment. See `DEPLOYMENT.md` for the exact errors and what was checked instead.

## Still unverified
Real all-MiniLM-L6-v2 behaviour, any real LLM provider, PaddleOCR, native Windows, Docker builds/runs.

## Final-phase note
The M9 results above were re-checked after the final phase: see `docs/FINAL_VERIFICATION.md` for the final test, coverage, audit and live end-to-end results, and `docs/FAILURE_MATRIX.md` (now checked against the original assessment PDF).
