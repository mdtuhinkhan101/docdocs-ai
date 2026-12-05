# Frontend (Milestone 7): DocDocs AI web app

Next.js 16 (App Router) + TypeScript + Tailwind CSS 4 + lucide-react + SWR. No UI kit, no chart library (charts are small SVG components), no mock data: every number, row and status on screen comes from the FastAPI backend.

## Architecture
```
Browser ──► Next.js server ──────────► FastAPI (X-API-Key) ──► PostgreSQL / Redis / worker
            /api/proxy/[...path]
            (adds the key, allow-list)
```
* **The API key never reaches the browser.** The browser calls `/api/proxy/api/v1/...` on the same origin. The route handler `src/app/api/proxy/[...path]/route.ts` reads `API_KEY` and `BACKEND_URL` from the *server* environment (never `NEXT_PUBLIC_*`) and adds the `X-API-Key` header when it calls the backend. Backend authentication is unchanged: the backend still returns 401 to every request without the key.
* Proxy hardening: only `/health`, `/health/live` and `/api/v1/**` are reachable (no `/docs`, `/openapi.json`, path tricks, encoded slashes); a key sent by the browser is replaced; cross-origin writes (a different `Origin`) get 403; only a safe subset of response headers is passed back; uploads are streamed, not buffered; a backend outage becomes a clear 502.
* **There are no user accounts.** Anyone who can reach the frontend server can use everything the API key allows. Run it on `localhost`/a trusted network, or put real authentication in front of it (reverse proxy, VPN). The "reviewer name" on corrections is a label stored in the browser, not an identity.
* Filters, search text and pages live in the URL, so every list is shareable and the back button works.
* Live status: dashboard and document list refresh every few seconds while documents are queued/processing; the upload page and document page poll `/documents/{id}/status`.

## Pages
| Route | What it does (all data from the API) |
|---|---|
| `/` Dashboard | document totals (processed / processing / failed), invoices, needing review, duplicate candidates, open validation issues, charts (status, type, review), recent activity, pipeline/queue facts, value by currency (never summed across currencies) |
| `/upload` | drag-and-drop or multi-select; client-side check of type/size/count; real upload progress; per-file result (accepted / duplicate / rejected with reason); live processing status with stage and %, link to details, **Retry** for failed documents |
| `/documents` | search by file name, filters (status, file type), pagination, progress, error text, per-row Reprocess/Retry (with confirmation, resume vs full, discard-corrections), "Retry all failed" |
| `/documents/[id]` | filename, hash, live progress/stage/attempts, tabs: **Invoices** (with source page/sheet), **Pages** (extracted text per page or sheet chunk, method, OCR confidence), **History** (processing events), **Errors** |
| `/invoices` | filters: supplier, number, review status, currency, dates, total range |
| `/invoices/[id]` | every field with value, **AI-extracted vs Manually corrected** label, original AI value struck through when corrected, confidence, source reference; line items; why it needs review; validation issues (acknowledge/re-open); validation history; duplicate candidates; **Correct fields** dialog (required reason, only changed fields sent, per-field server errors); append-only correction history; **Revalidate** |
| `/validation` | cross-invoice list of issues (latest run of each current invoice), filters (severity, status, rule), acknowledge/re-open with note |
| `/duplicates` | candidates side by side with score and a signal-by-signal explanation; **Confirm duplicate** / **Dismiss** with note; Confirmed / Dismissed tabs |
| `/cross-checks` | choose 2+ processed documents, run the comparison, list earlier runs; `/cross-checks/[id]`: summary, per-invoice field table (mismatches first), unmatched invoices, "not comparable" (different currencies), recommended follow-up |
| `/search` | keyword and semantic mode, all filters, relevance/similarity, where it matched, highlighted snippets; **semantic 503 → explanation and one-click switch to keyword search**; notice when only the lexical stand-in is active or the index is incomplete |
| `/settings` | service health (database, Redis, pgvector, workers), queue, semantic status, "Recover stalled documents", "Update semantic index", reviewer name |

## Backend change in this milestone
`GET /api/v1/validation-issues` (paginated; filters `severity`, `resolution_status` (default `open`), `rule_code`, `document_id`) was added because no endpoint listed issues across invoices. It has an integration test. All other endpoints are unchanged.

## Configuration (server side only)
`frontend/.env.local` (git-ignored; template: `frontend/.env.example`):
```
BACKEND_URL=http://127.0.0.1:8000
API_KEY=<the same value as API_KEY in the backend .env>
```

## Run
```bash
cd frontend
npm ci
npm run dev                 # development, http://localhost:3000
npm run build && npm start  # production build
```

## Tests
```bash
cd frontend
npm test            # 89 unit/component/integration tests (Vitest + Testing Library)
npm run typecheck
npm run build
```
What the automated tests cover: proxy (key injection, allow-list, CSRF check, header filtering, error mapping), API client (error mapping, query strings, 503/network), formatting/validation helpers, correction diff logic, and the user flows of every page (loading, success, empty and error states; upload validation/progress/duplicates/failures/retry; document list filters and pagination; invoice review and corrections including server field errors; validation and duplicate decisions; cross-check creation and report; keyword/semantic search including 503; system health and maintenance actions). These tests use a small fetch stand-in for the backend; that stand-in exists only in `frontend/test/`.

### Live end-to-end check (real stack, no mocks)
`frontend/e2e/live_e2e.py` drives a real Chrome (Playwright) against Next.js → proxy → FastAPI → PostgreSQL/Redis/worker with the synthetic demo data from `scripts/seed_demo_data.py`: it uploads through the UI, watches the real worker process the file, opens documents/invoices, corrects a field, acknowledges an issue, confirms a duplicate, creates a cross-check, searches, checks tablet layouts, and verifies the API key is absent from every request, page and JavaScript bundle. It needs a clean database (a second run would upload an already-known file). See the README for the commands. Screenshots from the last run are in `docs/screenshots/`.

## Limitations
* No authentication or roles in the web app (see above).
* Pages were checked in Chrome at 1440 px and 820 px (tablet). Phones, Firefox and Safari were not tested. Accessibility was considered (labels, roles, contrast, keyboard-reachable controls) but no audit tool was run.
* Semantic search in the UI is only as available as the backend: in the build environment the real MiniLM model could not be installed, so the semantic screens were exercised for the "unavailable (503)" and "lexical stand-in" states, not with real embeddings.
* Search relevance is shown as the raw full-text rank (relative bar); it is not a percentage.
* Pagination is page-number based; very large result sets are not virtualised.
* Docker for the frontend is not provided (not buildable in the build environment).

## Milestone 8 changes
* Search page: a third mode **Hybrid** (keyword + semantic, fused) with chips showing which leg found each invoice and a notice when only keywords were available or the semantic model is a stand-in.
* Source references show where on the page a value was found (`34-37% down the page`) when a bounding box was stored.
* 91 tests (was 89). Still no login screen: the app is for localhost use and the API key lives only in the server-side proxy.
