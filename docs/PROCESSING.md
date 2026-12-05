# Document processing (Milestone 3)

```mermaid
flowchart TD
  W[RQ worker: process_document] --> C{claim queued -> processing}
  C -->|already claimed| S[skip duplicate job]
  C --> P[run_pipeline]
  P --> F{file type}
  F -->|pdf| PDF[PyMuPDF page by page]
  F -->|jpg/png/tiff| IMG[Pillow frame by frame]
  F -->|xlsx| X[openpyxl read-only stream]
  F -->|xls| XL[pandas + xlrd per sheet]
  F -->|csv| CSV[encoding + delimiter detection, streamed]
  PDF -->|text layer >= 25 chars| T[use digital text]
  PDF -->|scanned page| R[render 200 DPI]
  IMG --> R
  R --> PRE[preprocess: standard or robust]
  PRE --> OCR[OCR engine: Tesseract / Paddle]
  OCR -->|confidence < 0.80 in standard mode| RB[retry with robust preprocessing]
  OCR -->|confidence < 0.45| ROT[OSD rotation retry]
  T & OCR & X & XL & CSV --> SAVE[save_page: upsert document_pages, update progress, own transaction]
  SAVE --> DONE[finish: completed / needs_review / failed]
```

## Page layout and optional Bangla OCR (Milestone 8)
Each page now also stores its layout (`document_pages.layout`): line bounding boxes and detected line-item tables (see EXTRACTION.md). `TESSERACT_LANG` accepts several languages, e.g. `eng+ben`;
a language whose data is not installed is dropped with a warning and OCR continues with the rest (English is the fallback), so an optional language pack cannot break OCR. On the 8-line synthetic check
(`evaluation/scripts/run_bangla_ocr_check.py`) `eng+ben` raised Bangla similarity from 0.02 to 0.45 and left English at 1.00. Install with `apt install tesseract-ocr-ben`. Bangla text is read, not extracted into fields.
Per-page failure reasons were already stored (`document_pages.error`) and are returned by the pages API.

## Source references
* PDF / image: `document_pages.page_number` (TIFF frame number for multi-page TIFFs).
* XLSX / XLS: `sheet_name`, `row_start`, `row_end`; each line in `content` starts with `[row N]` (physical row number, blank rows are skipped but still counted).
* CSV: `row_start`, `row_end`; row N = the N-th record in the file.
* `method` says how the text was obtained: `text_layer`, `ocr_tesseract`, `ocr_paddle`, `sheet`, `csv`.

## Final document status
| Situation | Status |
|---|---|
| All pages ok, some text found | `completed` |
| Some pages failed (they are retried on reprocess) | `needs_review` |
| Pages ok but no text at all (blank scan, empty sheet) | `needs_review` ("No text could be extracted") |
| A note such as "sheet cut at N rows" | `needs_review` |
| File unreadable (corrupted, password-protected, 0 pages) or every page failed | `failed` |

## Checkpoints and retry
Each page is committed in its own transaction. A rerun skips pages with status `done` and retries pages with status `failed`.
`POST /documents/{id}/reprocess` resumes; `POST /documents/{id}/reprocess?full=true` deletes saved pages and starts over.

## Known limitations
* Formula cells in XLSX return the value cached in the file (none if the file was never opened in a spreadsheet program).
* XLS files are read sheet by sheet with pandas (the format is limited to 65,536 rows per sheet).
* UTF-16 CSV needs a byte-order mark; UTF-32 is rejected.
* OCR quality on severely degraded scans is poor (see the evaluation report); such pages show low `ocr_confidence`.
* Only English OCR data is installed by default (`TESSERACT_LANG`).

---

# Background processing (Milestone 6)

```
POST /documents --> file saved + documents row (queued) --> RQ job "doc-<id>" in Redis
worker: claim (atomic UPDATE) -> text_extraction (page by page, each page committed) -> segmentation -> invoice_extraction
        -> validation -> indexing (embeddings, optional) -> done | needs_review | failed
```

| Concern | How it works | Verified by |
|---|---|---|
| Several uploads | one request may carry up to `MAX_FILES_PER_REQUEST` files; identical bytes (sha256) are reported as `duplicate`, not queued twice | M2 tests, e2e test (9 documents) |
| Progress | `GET /documents/{id}/status`: `stage`, `pages_done/page_count`, `overall_progress_percent` (0-100 across the whole pipeline), `attempts`, `queue_state` (RQ's view); `GET /documents/{id}/events` is the history | `test_jobs.py`, e2e test (status read while a worker is mid-OCR) |
| Incremental saving | every page is committed as soon as it is extracted (the checkpoint); a document's invoices are written in one transaction when extraction finishes, and validation/embedding results are saved by their own stages | pipeline + e2e crash test |
| Duplicate jobs | job id = `doc-<document id>`; creation is guarded by a per-document Redis lock; and a worker can only *claim* a document that is `queued` (atomic UPDATE), so even a duplicate job is skipped | `test_concurrent_enqueues...`, `test_the_same_document_processed_by_two_threads_runs_once`, e2e test with 3 competing worker processes |
| Transient failures | database/Redis/IO/timeout errors are retried inside the job, up to `JOB_MAX_ATTEMPTS` (3) with a growing delay; bugs and unreadable files are not retried | `test_jobs.py` |
| Worker crash | a killed worker cannot update the database, so the document stays `processing`. Every page saved refreshes `updated_at`; after `PROCESSING_STALE_SECONDS` without progress (and no live worker heartbeat) the document counts as abandoned. `python -m app.workers.run` runs recovery on start and every `RECOVERY_INTERVAL_SECONDS`; `POST /jobs/recover` does it on demand. Recovery re-queues it (resuming from the saved pages) or, after `JOB_MAX_ATTEMPTS` interrupted attempts, marks it `failed` with an explanation | e2e tests: worker SIGKILLed mid-OCR, resumed with unchanged earlier pages; a worker that keeps dying ends `failed` and can be reprocessed |
| Reprocessing | `POST /documents/{id}/reprocess` (resumes; `full=true` restarts), `POST /documents/reprocess-failed?limit=` (bulk; skips documents with manual corrections); refuses documents with corrections unless `discard_corrections=true` | `test_api_contract.py`, M5 tests |
| Redis down at upload | the file is kept, the response says `queued: false` with a warning; reprocess re-queues it | M2 tests |
| Graceful stop | SIGTERM lets the running job finish | e2e test |

Run a worker with `python -m app.workers.run` (what Docker Compose uses). A plain `rq worker documents` still works but does no crash recovery.
`WORKER_SIMPLE=true` runs jobs in the worker process instead of a forked work horse; use it where `fork` does not exist (native Windows). That mode has **not** been tested.

Limits: recovery decides by silence, so a single page that takes longer than `PROCESSING_STALE_SECONDS` without a live worker heartbeat could be re-queued (default 15 min; OCR is limited to 60 s per page). Invoices of one document are saved together, so a crash during extraction redoes extraction (not OCR). RQ failed-job registry entries are not cleaned automatically.
