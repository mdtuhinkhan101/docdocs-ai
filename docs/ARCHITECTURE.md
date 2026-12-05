# Architecture & Implementation Plan (Milestone 1)

Status: design only. No feature code exists yet. Everything below is a plan, not a measured result.

## 1. System overview

Diagram (SVG, final version of the architecture): [`architecture.svg`](architecture.svg).

```mermaid
flowchart LR
  UI[Next.js dashboard] -->|REST + API key| API[FastAPI]
  API -->|metadata, status| PG[(PostgreSQL + pgvector)]
  API -->|save original| FS[(File storage /data/uploads)]
  API -->|enqueue doc:ID| R[(Redis)]
  R --> W[RQ worker]
  W --> ING[Ingestion: type detect, page iterator]
  ING --> PDF[PyMuPDF text layer]
  ING --> IMG[OpenCV/Pillow preprocess]
  IMG --> OCR[PaddleOCR -> Tesseract fallback]
  ING --> XLS[pandas/openpyxl per sheet]
  PDF & OCR & XLS --> PAGES[document_pages: text + page/sheet ref]
  PAGES --> SEG[Invoice segmentation]
  SEG --> LLM[LLM extractor: schema JSON + grounding check]
  LLM --> VAL[Validation engine]
  VAL --> PG
  W --> EMB[Local embedding model] --> PG
```

Request flow: upload -> validate (extension, magic bytes, size) -> store file + sha256 -> `documents` row (`queued`) -> RQ job `doc-<id>` -> worker processes page by page, checkpointing in the DB -> extraction -> validation -> `needs_review` or `completed`.

## 2. Key design decisions (plain language)

| Decision | Why |
|---|---|
| Sync SQLAlchemy 2 + psycopg3, Alembic migrations | RQ workers are synchronous; one DB style for API and worker keeps code simple. |
| Page-by-page generator, never `list(pages)` | PyMuPDF opens lazily; a 1000-page PDF is processed one page at a time, so memory stays flat. |
| `document_pages` table as checkpoint | Each page's text is saved as soon as it is done. A retry skips finished pages (resumable). |
| Text layer first, OCR only if a page has too little text | OCR is the slowest step. Digital PDFs never touch it. |
| OCR engine interface: PaddleOCR primary, Tesseract fallback | Fallback triggers on exception or low mean confidence. Which is better is decided by measurement, not assumption. |
| Invoice segmentation step | A ~1000-page PDF is almost certainly many invoices, not one. Pages are grouped into invoice segments (heuristics on "Invoice No"/page numbering, LLM only for ambiguous boundaries). Each segment is extracted separately. |
| LLM behind a `Provider` interface (Anthropic, OpenAI-compatible, none) | Configured by env vars. Without a key, a rule-based extractor runs so the app still works. |
| Grounding check on LLM output | Each extracted value must be found in the source text (normalised). If not, it is set to `null` and flagged. This is the main defence against invented values. |
| Money as `Decimal` / `NUMERIC(18,4)` | No float rounding errors. Tolerance is configurable (`VALIDATION_TOLERANCE`). |
| Keyword search: Postgres `tsvector` + GIN. Semantic: pgvector HNSW | Both in one database, no extra service. |
| Embeddings: local `sentence-transformers` (MiniLM, 384-d), optional API provider | Works offline, no extra key. |
| Duplicate job prevention | RQ `job_id=doc-<id>`, plus a DB status transition (`UPDATE ... WHERE status IN (...)`) so two workers cannot both start the same document. File-level duplicate: same sha256 is detected at upload. |
| Security | Extension + magic-byte check, size limit, random server-side filenames (no path traversal), API-key header, CORS allowlist, secrets only from env, PDF page cap and timeouts, parameterised SQL only. |

## 3. Database schema

```mermaid
erDiagram
  documents ||--o{ document_pages : has
  documents ||--o{ invoices : yields
  documents ||--o{ processing_events : logs
  invoices ||--o{ line_items : has
  invoices ||--o{ validation_issues : has
  invoices ||--o{ manual_corrections : has
  invoices ||--o{ invoice_embeddings : has
  documents {
    uuid id PK
    text original_name
    text stored_path
    text sha256 UK
    text file_type
    bigint size_bytes
    int page_count
    text status "queued|processing|completed|needs_review|failed"
    int attempts
    text error_message
    timestamptz created_at
    timestamptz updated_at
  }
  document_pages {
    uuid id PK
    uuid document_id FK
    int page_number "or sheet index"
    text sheet_name "nullable"
    text method "text_layer|ocr_paddle|ocr_tesseract|sheet"
    text text
    float ocr_confidence
    tsvector tsv
    text status
  }
  invoices {
    uuid id PK
    uuid document_id FK
    int page_start
    int page_end
    text invoice_number
    date invoice_date
    text supplier_name
    text customer_name
    numeric subtotal
    numeric tax
    numeric total
    text currency
    jsonb confidence
    jsonb source_refs
    text review_status "ok|needs_review|corrected"
  }
  line_items {
    uuid id PK
    uuid invoice_id FK
    int position
    text description
    numeric quantity
    numeric unit_price
    numeric amount
  }
  validation_issues {
    uuid id PK
    uuid invoice_id FK
    text rule_code
    text severity "error|warning"
    text field
    text message
    jsonb details
    bool resolved
    int run_id
  }
  manual_corrections {
    uuid id PK
    uuid invoice_id FK
    text field
    text old_value
    text new_value
    text corrected_by
    timestamptz created_at
  }
  processing_events {
    uuid id PK
    uuid document_id FK
    text stage
    text status
    text message
    int duration_ms
    timestamptz created_at
  }
  invoice_embeddings {
    uuid id PK
    uuid invoice_id FK
    text chunk_text
    vector_384 embedding
  }
```

Indexes: `documents(sha256)` unique, `documents(status, created_at)`, `invoices(invoice_number, supplier_name)` (duplicate detection), GIN on `document_pages.tsv`, HNSW on `invoice_embeddings.embedding`.

## 4. REST API (planned)

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/documents` | Upload multiple files, returns ids |
| GET | `/api/v1/documents` | Paginated list, filters (status, type, date, text) |
| GET | `/api/v1/documents/{id}` | Metadata, status, history |
| GET | `/api/v1/documents/{id}/status` | Progress (pages done / total) |
| GET | `/api/v1/documents/{id}/invoices` | Extracted results |
| POST | `/api/v1/documents/{id}/reprocess` | Retry failed or reprocess |
| GET | `/api/v1/invoices/{id}` | Invoice + line items + validation |
| PATCH | `/api/v1/invoices/{id}` | Manual correction (audited), re-runs validation |
| GET | `/api/v1/invoices/{id}/validation` | Issues and history |
| POST | `/api/v1/validation/cross-check` | PDF-PDF / PDF-Excel comparison |
| GET | `/api/v1/search?q=&mode=keyword\|semantic` | Search |
| GET | `/api/v1/stats` | Dashboard counters |
| GET | `/health` | Liveness (DB, Redis) |

## 5. Validation rules (Task 3)

Missing required fields; non-numeric or negative amounts; `subtotal + tax = total` within tolerance; `sum(line amounts) = subtotal`; `qty * unit_price = amount`; unsupported currency; future or unparsable date; duplicate invoice (same number + supplier, or same total + date + supplier); cross-check PDF-PDF and PDF-Excel by invoice number comparing total, tax, line count. Any `error`, or confidence below threshold, sets `needs_review`. Every run is stored with a `run_id` (validation history).

## 6. Folder structure

```
docdocs-ai/
  backend/app/{api/routes, core, db/models, db/migrations, schemas,
               services/{ingestion,extractors,ocr,ai,validation,search}, workers}
  backend/tests/{unit,integration,fixtures}
  frontend/src/{app,components,lib,hooks}
  evaluation/{dataset,scripts,reports}
  docs/   scripts/
  docker-compose.yml (Milestone 2)   .env.example   README.md (Milestone 9)
```

## 7. Risks

| # | Risk | Mitigation |
|---|---|---|
| 1 | **PaddleOCR is heavy**: large install, slow on CPU, often fiddly on newest Python. | Docker image on Python 3.11; OCR engine selectable by env; measure both engines on the dataset and report numbers; skip OCR whenever a text layer exists. |
| 2 | **1000-page PDF time**: at several seconds per OCR page this can take an hour or more. | Page checkpoints, parallel page batches, progress reporting; document honestly the measured throughput. Test with a generated large PDF. |
| 3 | **No real labeled dataset provided.** | Generate synthetic invoices with known ground truth (PDF, scanned JPG with noise/rotation, XLSX, CSV, corrupted files). Report clearly that metrics are on synthetic data, and optionally add public samples. |
| 4 | **LLM key may be missing or cost money.** | Provider interface plus rule-based fallback; tests use a mock provider so they never call a paid API. Real-LLM metrics only if you supply a key. |
| 5 | **Invoice boundary detection** inside large PDFs is heuristic. | Evaluate it separately; low-confidence boundaries flagged for review. |
| 6 | **pgvector must be installed** in Postgres. | Use the `pgvector/pgvector` Docker image. This sandbox has Postgres 16 but no pgvector, so semantic search is verified via Docker or a local build. |
| 7 | **Schedule**: about 3.5 days remain (deadline Dec 6, 03:15). | Strict milestone order; cut polish before core; see plan. |
| 8 | **Verification limits in this sandbox** (2 CPU, 7 GB RAM, network only through a proxy; Docker daemon not yet confirmed). | Tests run natively where possible; I will state exactly what was run and what was not. |

## 8. Realistic plan (to Dec 6, 03:15)

| When | Milestone | Output |
|---|---|---|
| Dec 2 (today) | M1 design, M2 backend foundation | Schema, migrations, upload + validation, compose |
| Dec 3 am | M3 processing pipelines | PDF/OCR/Excel/CSV with page refs, tests |
| Dec 3 pm | M4 extraction, M5 validation | Provider interface, grounding, rules, cross-check |
| Dec 4 am | M6 queue, API, search | RQ jobs, all endpoints, pgvector search |
| Dec 4 pm - Dec 5 am | M7 frontend | Dashboard, upload, review/correct, search |
| Dec 5 | M8 tests + evaluation | Real metrics report, bug fixing |
| Dec 5 night | M9 docs, diagrams, script | README, diagrams, AI disclosure, demo script |
| Dec 6 before 03:15 | Your part | Record video, finalize CV/references, reply-all |

You review at the end of each milestone; waiting time for review also eats the schedule, so quick reviews matter.

---

## 9. Design amendments after review (approved 2026-12-02)

1. **Embeddings.** `sentence-transformers/all-MiniLM-L6-v2` (384-d), loaded lazily. Semantic search is optional: if the model or the `vector` extension is missing, `/search` still runs keyword (tsvector) search and reports `semantic_available: false`. The migration creates `invoice_embeddings` only when pgvector can be enabled.
2. **API key.** Read only from the `API_KEY` environment variable (min. 16 chars, placeholder values rejected at startup). Compared in constant time. The browser never sees it: the Next.js app calls the API through its own server-side route handlers (Milestone 7), which attach the key. `.env` is git-ignored.
3. **Invoice segmentation (multi-signal).** Each page gets signals: invoice-header phrase ("Invoice", "Tax Invoice", "Facture"...), an invoice-number pattern, "Page X of Y" numbering (Y resets or X=1 means a new invoice; X>1 continues), supplier-block similarity with the previous page, and totals-block presence (marks the end). Signals are combined into a boundary score; segments below the threshold set `invoices.boundary_uncertain=true`, which forces `review_status=needs_review`. Signals and score are stored in `segmentation_signals`.
4. **Cross-verification of selected documents.** `POST /api/v1/cross-checks` takes `document_ids` (2 or more) and `mode` (`pdf_pdf` | `pdf_excel`). Invoices are matched by normalised invoice number (+ supplier), then total, tax, subtotal, date and line count are compared. Results live in `cross_checks` and `cross_check_findings` (match / mismatch / missing, with both values and both source refs).
5. **Source references.** `invoices.field_sources` maps each field to `{document_id, page, sheet, row, snippet}`; `line_items.source_ref` has the same shape. Spreadsheet pages store `sheet_name`, `row_start`, `row_end`.
6. **Duplicate detection (careful).** Only invoice-level: same normalised invoice number + same normalised supplier, or (when the number is missing) same supplier + date + total. Line items are never compared across invoices, so repeated legitimate lines (same product on many invoices, or twice on one invoice) are never flagged. The schema has no unique constraint on invoices or line items for this reason. A duplicate is a warning that links to the other invoice, not an automatic rejection. Identical file bytes are caught earlier by `documents.sha256`.
7. **Manual correction history.** `manual_corrections` is append-only (a DB trigger blocks UPDATE and DELETE; invoice FK is RESTRICT). Each row keeps `original_value` (what extraction produced), `previous_value`, `new_value`, `corrected_by`, `reason`, `created_at`. Reprocessing never deletes corrected invoices: old rows are marked `is_current=false` instead.

LLM: provider interface with `rule_based` (default, no key needed), `mock` (tests) and optional `anthropic` / `openai` selected via `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`.

## 10. Milestone 9 additions (security, deployment, quality evidence)
* **Request path now:** browser -> Next.js server (CSP and other headers, proxy allow-list, adds the API key) -> FastAPI. In FastAPI the order is: request-id/access log -> rate limiter and security headers (`core/ratelimit.py`) -> API-key check -> route. The limiter uses Redis fixed one-minute windows (buckets `default`, `upload`, `auth_fail`) and answers HTTP 429 with `Retry-After`; it fails open if Redis is down.
* **Upload pipeline:** size limit while streaming -> extension and magic bytes -> `.xlsx` zip safety from the zip index (entry count, total size, per-part ratio, unsafe or duplicate names, overlaps, encryption) -> image header limits -> stored under a random name. Nothing is decompressed to decide.
* **Containers:** `db`, `redis`, `api`, `worker`, `frontend`, each with a health check; the worker health check asks Redis for a fresh heartbeat of this host's RQ worker (`app/workers/healthcheck.py`). Docker itself is not verified (`DEPLOYMENT.md`).
* **Database:** unchanged in M9 (no migration). `DATABASE.md` is generated from the real schema. PostgreSQL JIT is switched off for application connections (it added about 0.9 s to small search queries).
* **Evidence:** `SECURITY.md` (threats, limits, audits), `FAILURE_MATRIX.md` (scenario to test mapping), `M9_VERIFICATION.md` (test and coverage results).
