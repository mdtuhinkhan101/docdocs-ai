# Milestone 7 verification record (actual results of the last run, 2026-12-02)

| Check | Result |
|---|---|
| Backend tests, Python 3.13.18, real PostgreSQL 16 + Redis | **421 passed** (6 min 20 s); M6 was 420, +1 test for `GET /validation-issues` |
| Backend tests, Python 3.11, same services | **421 passed** (5 min 39 s) |
| Frontend tests (Vitest, 4 files) | **89 passed** |
| `tsc --noEmit` (strict) | no errors |
| `next build` (Next.js 16.4.6, production) | compiled; 11 static pages generated; routes `/`, `/upload`, `/documents`, `/documents/[id]`, `/invoices`, `/invoices/[id]`, `/validation`, `/duplicates`, `/cross-checks`, `/cross-checks/[id]`, `/search`, `/settings`, `/api/proxy/[...path]` |
| Live browser check against the real stack (`frontend/e2e/last_run.txt`) | **31 passed, 0 failed** (also 31/31 in two earlier runs from a clean database) |
| API key in browser requests / page HTML / JS bundles / request headers | not found (4 checks inside the live check) |
| Proxy probes with curl | `/api/proxy/api/v1/stats` 200; path traversal 404; `/openapi.json` 404; cross-origin POST 403; backend called directly without key 401 |

Not verified: Docker, native Windows, Firefox/Safari/phones, real MiniLM embeddings (semantic UI exercised only for the 503 and lexical-stand-in states).
