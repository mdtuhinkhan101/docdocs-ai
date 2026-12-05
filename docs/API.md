# REST API reference (Milestone 6)

Interactive documentation: `http://localhost:8000/docs` (Swagger UI, **Authorize** button for the API key) and `/redoc`. Set `DOCS_ENABLED=false` to hide them.
The inventory below is generated from the real OpenAPI schema (`scripts/dump_endpoints.py`).

## Conventions
* **Authentication:** every endpoint except `/health` and `/health/live` needs the header `X-API-Key: <API_KEY>` (constant-time comparison; the key comes only from the environment).
* **Lists** (`GET /documents`, `/invoices`, `/documents/{id}/invoices|events|pages`, `/duplicates`, `/cross-checks`) return `{"items": [...], "total": n, "page": 1, "page_size": 20, "pages": k}`. Query parameters `page >= 1`, `1 <= page_size <= 100` (200 for events/duplicates/cross-checks, 50 for pages); larger values return 422.
* **Errors** always look like `{"detail": <text or list of field errors>, "code": "<not_found|unauthorized|validation_error|conflict|...>", "request_id": "..."}`. The same id is in the `X-Request-ID` response header (send your own `X-Request-ID` to correlate). 422 bodies never echo the submitted values. 500 bodies never contain internals; details are only in the server log.
* **Status codes:** 202 for queued work (upload, reprocess), 201 for created records (validation run, cross-check, correction), 404 unknown id, 409 state conflict (e.g. reprocessing a document that is being processed or has corrections), 413 body too large, 503 unavailable dependency (semantic search).
* **Filters are validated:** enums (`status`, `file_type`, `review_status`) are closed lists, `currency` is 3 letters, dates are ISO, decimals are bounded.
* Responses never contain server file paths (`stored_path` is not exposed), connection strings or keys; this is covered by a test.
* Health: `GET /health` (database, Redis, pgvector, worker count; 503 when the database or Redis is down) and `GET /health/live` (process only).

## Endpoint inventory
36 operations

| Area | Method | Path | Summary | Success | Auth |
|---|---|---|---|---|---|
| health | GET | `/health` | Readiness: database, Redis, pgvector, workers (no authentication) | 200 | no |
| health | GET | `/health/live` | Liveness: the API process is running (no dependencies checked) | 200 | no |
| documents | GET | `/api/v1/documents` | List documents (paginated, filterable) | 200 | X-API-Key |
| documents | POST | `/api/v1/documents` | Upload one or more documents (queued for background processing) | 202 | X-API-Key |
| documents | POST | `/api/v1/documents/reprocess-failed` | Re-queue failed documents in bulk | 202 | X-API-Key |
| documents | GET | `/api/v1/documents/{document_id}` | Get Document | 200 | X-API-Key |
| documents | GET | `/api/v1/documents/{document_id}/events` | Processing history of a document | 200 | X-API-Key |
| documents | GET | `/api/v1/documents/{document_id}/pages` | Extracted text per page (or spreadsheet chunk) | 200 | X-API-Key |
| documents | POST | `/api/v1/documents/{document_id}/reprocess` | Reprocess a failed/finished document | 202 | X-API-Key |
| documents | GET | `/api/v1/documents/{document_id}/status` | Processing status and progress | 200 | X-API-Key |
| invoices | GET | `/api/v1/documents/{document_id}/invoices` | Invoices extracted from one document | 200 | X-API-Key |
| invoices | GET | `/api/v1/invoices` | List extracted invoices (paginated, filterable) | 200 | X-API-Key |
| invoices | GET | `/api/v1/invoices/{invoice_id}` | One invoice with line items, sources and the original AI extraction | 200 | X-API-Key |
| validation | GET | `/api/v1/cross-checks` | Cross-document verification runs (paginated) | 200 | X-API-Key |
| validation | POST | `/api/v1/cross-checks` | Create Cross Check | 201 | X-API-Key |
| validation | GET | `/api/v1/cross-checks/{check_id}` | Get Cross Check | 200 | X-API-Key |
| validation | GET | `/api/v1/duplicates` | Duplicate candidates (paginated) | 200 | X-API-Key |
| validation | PATCH | `/api/v1/duplicates/{candidate_id}` | Resolve Dup | 200 | X-API-Key |
| validation | GET | `/api/v1/invoices/{invoice_id}/corrections` | Correction History | 200 | X-API-Key |
| validation | POST | `/api/v1/invoices/{invoice_id}/corrections` | Correct Invoice | 201 | X-API-Key |
| validation | GET | `/api/v1/invoices/{invoice_id}/duplicates` | Invoice Duplicates | 200 | X-API-Key |
| validation | POST | `/api/v1/invoices/{invoice_id}/duplicates/detect` | Detect | 200 | X-API-Key |
| validation | GET | `/api/v1/invoices/{invoice_id}/validation` | Get Validation | 200 | X-API-Key |
| validation | POST | `/api/v1/invoices/{invoice_id}/validation` | Rerun Validation | 201 | X-API-Key |
| validation | GET | `/api/v1/invoices/{invoice_id}/validation/history` | Validation History | 200 | X-API-Key |
| validation | GET | `/api/v1/validation-issues` | Validation issues of current invoices (latest run of each; paginated) | 200 | X-API-Key |
| validation | PATCH | `/api/v1/validation-issues/{issue_id}` | Resolve Issue | 200 | X-API-Key |
| search | GET | `/api/v1/search/keyword` | Keyword search (PostgreSQL full-text, GIN indexes) | 200 | X-API-Key |
| search | GET | `/api/v1/search/hybrid` | Hybrid search: keyword and semantic rankings fused (reciprocal rank fusion) | 200 | X-API-Key |
| search | GET | `/api/v1/search/semantic` | Semantic search (local embeddings + pgvector cosine similarity) | 200 | X-API-Key |
| search | POST | `/api/v1/search/semantic/reindex` | Embed invoices that have no (or an outdated) embedding | 200 | X-API-Key |
| search | GET | `/api/v1/search/status` | Can semantic search run in this environment? | 200 | X-API-Key |
| jobs | GET | `/api/v1/jobs/queue` | Queue and worker counts from Redis | 200 | X-API-Key |
| jobs | POST | `/api/v1/jobs/recover` | Re-queue documents abandoned by a crashed worker | 200 | X-API-Key |
| dashboard | GET | `/api/v1/dashboard` | Dashboard statistics | 200 | X-API-Key |
| dashboard | GET | `/api/v1/stats` | Document counts (summary) | 200 | X-API-Key |

## Rate limiting (Milestone 9)
No endpoint was added or changed in M9. Every request except `/health*` and `OPTIONS` is counted per client address in one-minute windows: 300 requests, 20 uploads (`POST /api/v1/documents`), and 10 wrong API keys. Past a limit the API answers **HTTP 429** with the usual error body (`{"detail": ..., "code": "rate_limited", "request_id": ...}`) and the headers `Retry-After`, `X-RateLimit-Limit`, `X-RateLimit-Remaining` (0) and `X-RateLimit-Reset` (seconds). Successful answers carry `X-RateLimit-Limit`. Behind the frontend proxy all browsers share one address, so they share one bucket. Settings: `.env.example`.
