# Assessment checklist and failure-scenario matrix

Both parts are checked against the **original assessment document** (`Ai Engineer Task 1.3.pdf`, 3 pages: Scenario, Tasks 1-7, Technology Requirements, Deliverables). **Status** is `verified` only when an automated test or a live run in the build environment exercised it; otherwise the reason is given. Nothing marked unverified has been run.

## A. Requirement checklist (the PDF's own wording)
| PDF requirement | Where it is met | Evidence | Status |
|---|---|---|---|
| **Scenario:** many document types: invoices, receipts, scanned PDFs, images, Excel, CSV | One pipeline for all supported types | `tests/integration/test_pipeline.py`, robustness evaluation (10 good controls, all formats) | verified |
| **Scenario:** PDFs of "approx 1000 pages" | Page-by-page generator, per-page checkpoints | 1000-page / 795-invoice benchmark: 39.3 s, peak 435 MB, no failures (`evaluation/reports/m8_pipeline_benchmark_m8.md`). Digital text layer only: **a 1000-page scanned PDF was not benchmarked**; at the measured 1.2-2.5 s per scanned page it would take roughly 20-40 minutes on one worker (an estimate, not a measurement) | verified (digital), estimated (scans) |
| **Scenario:** "thousands of documents daily" | Queue + stateless workers; more workers can be started | Crash recovery and multi-process tests; **no load test at thousands of documents per day was run** | partly verified |
| **Scenario:** PDF-PDF cross verification | `POST /api/v1/cross-checks` | `tests/integration/test_quality_api.py::test_pdf_to_pdf_verification_reports_field_discrepancies`; live in the walkthrough | verified |
| **Scenario:** PDF-Excel cross verification | same endpoint, spreadsheet rows as invoices | `::test_pdf_to_excel_verification_with_missing_and_mismatching_records`; live in the walkthrough | verified |
| **Task 1:** accept multiple PDF, JPG, PNG, TIFF, XLSX, XLS, CSV | `POST /api/v1/documents` takes several files | `tests/unit/test_file_validation.py`; robustness evaluation uploads every type | verified |
| **Task 1:** text from digital PDFs | PyMuPDF text layer, no OCR | `tests/unit/test_extractors.py::test_digital_pdf_text_is_exact_and_uses_no_ocr` | verified |
| **Task 1:** OCR for scanned documents and images | Tesseract with preprocessing (deskew, rotation retry) | `test_scanned_pdf_uses_ocr_and_is_accurate`, `test_image_ocr`, OCR evaluation `m3_ocr_eval_py313.md` | verified (Tesseract); PaddleOCR **unverified**; optional Bangla OCR checked on 8 synthetic lines only |
| **Task 1:** parse structured spreadsheet data | openpyxl / xlrd / csv, row references kept | `test_excel_multi_sheet_with_row_references`, `test_csv_encodings` | verified |
| **Task 1:** multi-page PDFs | page generator | `test_pdf_extraction_is_lazy_generator`, benchmark | verified |
| **Task 1:** multiple sheets | each sheet chunked, sheet name kept | `test_excel_multi_sheet_with_row_references` (xlsx and xls) | verified |
| **Task 1:** poor image quality | contrast/denoise/deskew; low confidence is flagged | `test_poor_quality_scan_still_reads_most_text`, `test_upside_down_scan_is_corrected_by_rotation_retry`; noisy/combined scans in the evaluation score lower (see final report) | verified, accuracy lower on poor scans |
| **Task 1:** corrupted files | clean failure with a reason, or refusal at upload | `test_garbage_pdf_raises_clear_error`, `test_truncated_xlsx_bad_xls_bad_png_raise`, robustness evaluation (12/12 bad inputs handled) | verified |
| **Task 2:** extract invoice number, date, supplier, customer, subtotal, tax, total, currency, line items | `app/services/invoices/` | `tests/unit/test_invoice_*`, labelled evaluation | verified on synthetic data; **no real-world invoices were available** |
| **Task 2:** return structured JSON | `GET /api/v1/invoices/{id}` (values, confidence, source references, original extraction) | `tests/integration/test_invoice_pipeline.py` | verified |
| **Task 2:** missing/uncertain information without inventing values | `null` + review flag; every value must be found in the source text (grounding) | `test_missing_raw_value_is_missing_not_invented`, `test_hallucinated_values_are_rejected_by_grounding`. **Measured on the held-out corpora: 1 value predicted where the label is null, in each batch** (see final report), so the "never invents" claim holds for the grounding mechanism, not as a measured zero | verified, with measured exceptions |
| **Task 2 / Technology:** "an LLM API" | optional provider interface (`anthropic` or `openai`-compatible; falls back to the rule-based extractor on error) | tested with a mock only. **No real LLM was ever called; the measured accuracy is for the rule-based extractor** | **unverified (real LLM)** |
| **Task 3:** missing fields, incorrect numeric values | validation rules | `tests/unit/test_validation_rules.py` | verified |
| **Task 3:** duplicate invoices | duplicate scoring and review | `tests/unit/test_duplicates.py` | verified |
| **Task 3:** subtotal / tax / line items / total inconsistencies | arithmetic rules with tolerance | `tests/unit/test_validation_rules.py`, `evaluation/reports/m5_validation_eval_py313.md` | verified |
| **Task 3:** flag records needing manual review | `review_status`, `review_reasons`, dashboard counts | `tests/integration/test_quality_api.py` | verified |
| **Task 4:** REST APIs: upload, status, extracted results, search, corrections, failed-job reprocessing | 36 operations (`docs/API.md`) | `tests/integration/*` | verified |
| **Task 4:** background processing for OCR and AI work | Redis + RQ worker, retries, crash recovery | `tests/integration/test_worker.py`, `test_jobs.py`, `test_e2e_processes.py` (real processes) | verified |
| **Task 5:** store metadata, extracted text, structured results, validation errors, processing history | 12 tables (`docs/DATABASE.md`) | `tests/integration/test_schema.py` | verified |
| **Task 5:** keyword-based filtering | PostgreSQL full-text search, filters | `tests/integration/test_search.py` | verified |
| **Task 5:** semantic search | pgvector + local sentence-transformers | logic tested with a lexical stand-in model; **the real all-MiniLM-L6-v2 was never loaded (model download blocked)**; the app reports "unavailable" honestly and keyword/hybrid keep working | **unverified (real model)** |
| **Task 6:** upload multiple documents, monitor progress | Upload page, document status | live Chrome test `frontend/e2e/live_e2e.py`; walkthrough | verified |
| **Task 6:** inspect extracted information, review validation errors | Invoice review page | same | verified |
| **Task 6:** correct values | correction dialog with mandatory reason, history | same; `test_correction_updates_value_keeps_original_and_records_history` | verified |
| **Task 6:** search processed documents | Search page | same | verified |
| **Task 7:** automated tests for processing, OCR, spreadsheet parsing, AI extraction, validation, API, failure scenarios | 474 backend + 96 frontend tests | `docs/M9_VERIFICATION.md`, `docs/FINAL_EVALUATION_REPORT.md` | verified |
| **Task 7:** labelled dataset, actual accuracy, processing time, success and failure rate | synthetic labelled corpora (dev + 2 held-out batches) and a robustness set | `docs/FINAL_EVALUATION_REPORT.md`. Held-out field accuracy is 77.0 % and 80.8 %, 0 % invoices fully exact. **All data is synthetic; no real-world accuracy exists.** | verified (synthetic) |
| **Technology:** Python OCR, pandas/openpyxl, PostgreSQL, Redis, vector DB | Tesseract, openpyxl/xlrd/pandas, PostgreSQL, Redis/RQ, pgvector; Next.js + FastAPI instead of NestJS | design decisions in `docs/ARCHITECTURE.md` | n/a (alternatives explained) |
| **"Smooth performance, high speed, scalability, reliability, strong security"** | benchmark, workers, retries, M9 security | benchmark, `docs/SECURITY.md`, audits | verified within the limits stated above |
| **Deliverable 1-3:** repository, README, architecture diagram and schema | git history, `README.md`, `docs/architecture.svg`, `docs/ARCHITECTURE.md`, `docs/DATABASE.md` | | verified |
| **Deliverable 4-5:** working API and frontend, four pipelines | see above | live runs | verified |
| **Deliverable 6-7:** tests and evaluation report | `docs/M9_VERIFICATION.md`, `docs/FINAL_EVALUATION_REPORT.md` | | verified |
| **Deliverable 8:** recorded walkthrough | `docs/video/` MP4 recorded from the real app | | see final report |
| **Deliverable 9:** AI prompts and disclosure | `docs/AI_PROMPTS.md`, `docs/AI_USAGE_DISCLOSURE.md` | | provided |

**Corrections to the earlier version of this file:** the requirement areas were previously inferred because the PDF was not at hand. The PDF items "OCR tests", "AI extraction tests" and "document success rate and failure rate" now have explicit rows. The success/failure rate was previously only the 100 % on well-formed evaluation files; the robustness evaluation (row 40 below) measures bad input as well.

## B. Failure scenarios
**About "Status":** `verified` means a test or a live run exercised it.

| # | Requirement area | Failure scenario | Expected behaviour | Mechanism | Evidence (test or live check) | Status |
|---|---|---|---|---|---|---|
| 1 | Upload | File larger than the limit | Rejected with a clear reason; temp file removed | streamed size check | `tests/unit/test_file_validation.py::test_oversize_file_rejected_and_temp_file_removed`, `tests/integration/test_upload_api.py::test_oversize_file_rejected` | verified |
| 2 | Upload | Whole request body too large | HTTP 413 before reading it | `Content-Length` check in `main.py` | `tests/integration/test_api_contract.py::test_oversized_request_is_rejected` | verified |
| 3 | Upload | Renamed or fake file (`.exe` called `.pdf`) | Rejected by extension allow-list and magic bytes | `file_validation.py` | `tests/unit/test_file_validation.py` (whole file) | verified |
| 4 | Upload (M9) | Zip bomb: tiny `.xlsx` that expands to gigabytes | Rejected at upload, no row, no file left | `check_zip_safety`: total size, per-part ratio, part count | `tests/unit/test_upload_hardening.py`, `tests/integration/test_upload_security.py::test_zip_bomb_workbook_is_rejected_by_the_api_and_leaves_no_file_or_row` | verified |
| 5 | Upload (M9) | Zip tricks: `../` paths, duplicate names, overlapping parts, encrypted parts | Rejected | `check_zip_safety` | `tests/unit/test_upload_hardening.py` (parametrised) | verified |
| 6 | Upload (M9) | XML "billion laughs" inside a workbook | Reader refuses it; nothing expands | `defusedxml` (openpyxl uses it when installed) | `test_xml_entity_expansion_bomb_is_refused_by_the_reader` | verified |
| 7 | Upload (M9) | Image with a huge pixel count or thousands of TIFF frames | Rejected from the header, never decoded | `check_image_safety` | `test_image_with_too_many_pixels_is_rejected_from_its_header`, `test_multi_frame_tiff_with_too_many_frames_is_rejected` | verified |
| 8 | Upload | One bad file in a batch | The others are still accepted | per-file handling | `tests/integration/test_upload_security.py::test_one_bad_file_in_a_batch_does_not_stop_the_good_one` | verified |
| 9 | Upload | Same file uploaded twice | Reported as duplicate, not processed twice | SHA-256 unique key | `tests/integration/test_upload_api.py` | verified |
| 10 | API protection (M9) | Too many requests from one client | HTTP 429 + `Retry-After` | Redis counters per client | `tests/integration/test_rate_limit.py` (11 tests) | verified |
| 11 | API protection (M9) | Someone guesses the API key | Locked out after 10 wrong keys per minute | `auth_fail` counter | `test_repeated_wrong_api_keys_are_blocked_even_with_the_right_key_afterwards` | verified |
| 12 | API protection (M9) | Redis is down | API keeps working, limits not enforced, warning logged (fail open) | `except RedisError` in the middleware | `test_redis_outage_fails_open_and_the_api_keeps_working` | verified |
| 13 | Authentication | Missing or wrong API key | HTTP 401, constant-time comparison | `core/security.py` | `tests/integration/test_api_contract.py::test_wrong_empty_and_query_string_keys_are_rejected` | verified |
| 14 | Processing | Corrupted PDF / image, password-protected PDF, zero-page PDF | Document `failed` with a readable reason, no crash | extractor errors | `tests/integration/test_pipeline.py::test_corrupted_pdf_marks_document_failed_with_reason`, `::test_corrupted_image_password_pdf_and_zero_page_pdf_fail_cleanly` | verified |
| 15 | Processing | Blank page / empty spreadsheet | Empty text, status `needs_review`, no error | | `tests/unit/test_extractors.py::test_blank_pdf_page_gives_empty_text_not_an_error`, `tests/integration/test_pipeline.py::test_empty_csv_needs_review` | verified |
| 16 | OCR | Upside-down or rotated scan | Rotation detected and corrected | OSD + retry | `tests/unit/test_extractors.py::test_upside_down_scan_is_corrected_by_rotation_retry` | verified |
| 17 | OCR (M8) | Bangla data not installed | English OCR continues; warning logged | `resolve_languages` | `tests/unit/test_ocr_preprocess.py::test_missing_optional_language_falls_back_without_breaking_english` | verified |
| 18 | OCR | PaddleOCR models unavailable | Falls back to Tesseract | engine factory | `tests/unit/test_ocr_preprocess.py`; **PaddleOCR itself never ran in the build environment** | unverified (Paddle) |
| 19 | Reliability | Worker killed mid-document | Another worker resumes from the saved pages | page checkpoints + recovery | `tests/integration/test_e2e_processes.py::test_killed_worker_is_recovered_and_resumes_from_the_saved_pages` (real processes) | verified |
| 20 | Reliability | Worker crashes on every attempt | Ends `failed`, not stuck forever | attempt counter | `::test_worker_that_keeps_crashing_ends_up_failed_not_stuck` | verified |
| 21 | Reliability | Same job delivered twice | Processed once | `UPDATE ... WHERE status` guard | `tests/integration/test_worker.py::test_duplicate_job_execution_is_prevented` | verified |
| 22 | Reliability | Stale `processing` document | Taken over only when stale | heartbeat/age check | `tests/integration/test_jobs.py::test_a_stale_processing_document_can_be_taken_over_but_a_fresh_one_cannot` | verified |
| 23 | Reliability (M9) | Worker container dead | Health check turns unhealthy | `app.workers.healthcheck` | `tests/unit/test_worker_healthcheck.py`; live: healthy with a worker, exit 1 after it stopped | verified (logic and live), Docker restart policy **unverified** |
| 24 | Extraction | Value not in the document | `null`, flagged, never invented | grounding check | `tests/unit/test_invoice_grounding.py::test_missing_raw_value_is_missing_not_invented`, `tests/unit/test_invoice_providers.py::test_missing_values_are_null_never_invented` | verified |
| 25 | Extraction | LLM returns an invented value | Rejected by grounding | `grounding.py` | `tests/unit/test_invoice_providers.py::test_hallucinated_values_are_rejected_by_grounding` | verified (with a mock LLM) |
| 26 | Extraction | LLM unavailable or invalid key | Falls back to rule-based | provider wrapper | `tests/unit/test_invoice_providers.py`; **no real LLM was ever called** | unverified (real LLM) |
| 27 | Extraction | Invoice stage crashes | Page text already saved, nothing lost | stage isolation | `tests/integration/test_invoice_pipeline.py::test_invoice_stage_crash_never_loses_text` | verified |
| 28 | Extraction | Unfamiliar layout / labels | Lower accuracy, flagged for review | review rules | held-out evaluation: 77.0 % and 80.8 % field accuracy, 0 % exact invoices (`evaluation/reports/m8_independent_eval_m8_heldout_first.md` = 77.0 %, `..._heldout2_first.md` = 80.8 %; the `..._after_tuning` report is explicitly not independent). Unchanged in M9 | **known weakness** |
| 29 | Validation | Totals do not add up, bad dates, missing fields | Issues recorded with severity | validation rules | `tests/unit/test_validation_rules.py`, `tests/integration/test_quality_api.py` | verified |
| 30 | Duplicates | Same invoice twice vs legitimate repeated line items | Candidates only for real duplicates | duplicate scoring | `tests/unit/test_duplicates.py` | verified |
| 31 | Corrections | Manual correction | Original kept; history append-only; stale candidates removed | corrections service | `tests/integration/test_quality_api.py::test_correction_updates_value_keeps_original_and_records_history`, `::test_correcting_a_number_removes_a_stale_candidate_suggestion` | verified |
| 32 | Search | Semantic model unavailable | HTTP 503 for semantic; keyword and hybrid still work | independent keyword leg | `tests/integration/test_search.py::test_semantic_unavailable_when_model_cannot_load_but_keyword_works`, `::test_hybrid_search_degrades_to_keyword_only_without_embeddings` | verified |
| 33 | Search | Real MiniLM quality | Unknown until `verify_semantic.py` is run | | script exists; refuses to run on a stand-in | **unverified** |
| 34 | Scale | 1000-page PDF with 795 invoices | Completes, memory flat, no failures | page-by-page generator, checkpoints | `evaluation/reports/m8_pipeline_benchmark_m8.md` (39.3 s for 1000 pages, 25 pages/s, peak 435 MB) | verified (synthetic, digital; scans not benchmarked at this size) |
| 35 | Database | JIT compiler slows search | JIT off for app connections | `db/session.py` | benchmark: hybrid 1.1 s to 0.2 s | verified |
| 36 | Frontend (M9) | Script injection / framing / MIME sniffing | Blocked by CSP, `X-Frame-Options`, `nosniff` | `src/lib/security.ts` | `frontend/test/security.test.ts`; real Chrome: 9 pages, 0 CSP violations, iframe blocked | verified |
| 37 | Frontend | Backend unreachable or 429 | Clear error shown; `Retry-After` passed through | proxy route | `frontend/test/proxy.test.ts` | verified |
| 38 | Deployment | Container build and run | | `Dockerfile`s, `docker-compose.yml` | `docker build` was attempted: **blocked, the registry returned 403** | **unverified** |
| 39 | Deployment | Compose health checks | `api`, `worker`, `frontend` report health; start order enforced | `healthcheck:` + `depends_on: service_healthy` | `docker compose config` accepts the file; each probe command was run natively | partly verified (syntax and probe commands; not a real `docker compose up`) |
| 40 | Task 7 (failure rate) | A mixed set of 10 good and 12 bad or edge files sent to the real API | Controls processed; bad files refused or failed with a reason; no 5xx, nothing stuck | all of the above | `evaluation/reports/final_robustness_eval.md` (10/10 controls, 12/12 bad inputs handled, 0 stuck) | verified (synthetic files) |
