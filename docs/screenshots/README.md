# Screenshots (retaken in the final phase from the final code)

Retaken on 2026-12-03 (final phase) with `frontend/e2e/live_e2e.py` (31 checks, all passing) from a real Chrome against the real stack (Next.js → proxy → FastAPI → PostgreSQL/Redis/worker). The data is the **synthetic** demo set from `scripts/seed_demo_data.py` (fictional companies and invoices). Desktop 1440 px wide; `t*` files are tablet (820 px).

| File | Page |
|---|---|
| 01-dashboard | Dashboard (statistics, charts, recent activity) |
| 02-documents, 02-documents-filtered | Document list; filtered by status |
| 03-upload-selected, 03-upload-done | Upload: file validation feedback; result with live processing status |
| 04..06-document-detail-* | Document detail: invoices, page-level text, processing history |
| 07-invoices | Invoice list |
| 08-invoice-review | Invoice inspection (AI-extracted values, confidence, sources, validation error) |
| 09-invoice-correction-modal, 10-invoice-corrected | Correcting a field with a reason; manually corrected value, AI original, correction history |
| 11-validation | Validation issues |
| 12-duplicates, 13-duplicates-confirmed | Duplicate candidates; after a confirm decision |
| 14-cross-check-report | Cross-document field-level discrepancy report (PDF vs Excel) |
| 15-search-keyword, 16-search-semantic-unavailable | Keyword results; semantic 503 message with switch to keyword search |
| 17-settings | System health |
| t1..t4 | Tablet layout: dashboard, documents, invoices, navigation menu |
