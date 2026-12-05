# Document Intelligence System (Care Guide BD AI Engineer assessment)

Upload invoices (PDF, scans/images, Excel/CSV), process them in the background (text layer, OCR, invoice segmentation, field extraction with grounding),
validate them (arithmetic, dates, missing fields, duplicates, cross-document checks), correct them by hand with a full audit trail, and search them
(PostgreSQL full-text search + optional local-embedding semantic search).

## Status
| Milestone | State |
|---|---|
| 1 Architecture/plan, 2 backend foundation, 3 OCR + pipeline, 4 invoice extraction, 5 validation/duplicates/cross-check/corrections | done, approved |
| 6 REST API completion, background processing, keyword + semantic search | done, approved |
| 7 Next.js frontend dashboard (`frontend/`) | done, approved |
| 8 Table-aware extraction, independent + held-out evaluation, chunked/hybrid search, 1000-page benchmark, optional Bangla OCR | done, approved |
| 9 Rate limiting, upload/zip-bomb hardening, security headers, frontend Dockerfile + compose health checks, audits, coverage, failure matrix | done, approved |
| Final phase: re-audit against the original assessment PDF, robustness evaluation, final QA, walkthrough video, AI disclosure | **final submission** |

Everything below was verified on Linux with Python 3.11 and 3.13, Node 22, real PostgreSQL 16 (+pgvector), real Redis and a real Chrome. **Not verified in the build environment:** Docker (could not be built or run),
the real all-MiniLM-L6-v2 model (not installable/downloadable there), PaddleOCR (models not downloadable), native Windows. See "Known limitations".

## Submission map (the assessment's deliverables)
| # | Deliverable | Where |
|---|---|---|
| 1 | Git repository | this repository (full history in the ZIP) |
| 2 | README and setup | this file (WSL2 setup below) |
| 3 | Architecture diagram, database schema | `docs/architecture.svg`, `docs/ARCHITECTURE.md`, `docs/DATABASE.md` |
| 4 | Working backend API and frontend | `backend/`, `frontend/` (36 REST operations, `docs/API.md`) |
| 5 | PDF, image, Excel, CSV pipelines | `backend/app/services/` (`docs/PROCESSING.md`, `docs/EXTRACTION.md`) |
| 6 | Automated tests and results | `backend/tests`, `frontend/test`; `docs/FINAL_VERIFICATION.md` |
| 7 | Evaluation report with measured metrics | `docs/FINAL_EVALUATION_REPORT.md`, `evaluation/` |
| 8 | Recorded walkthrough | `docs/video/CareGuide_AI_Document_Intelligence_Walkthrough.mp4` (how it was made: `docs/WALKTHROUGH.md`) |
| 9 | AI prompts and disclosure | `docs/AI_PROMPTS.md`, `docs/AI_USAGE_DISCLOSURE.md` |
| - | Requirement-by-requirement check against the assessment PDF | `docs/FAILURE_MATRIX.md` |

## Headline results (all measured on synthetic data; full detail in `docs/FINAL_EVALUATION_REPORT.md`)
* Held-out layouts (first measurement, not re-run): field accuracy **77.0 %** and **80.8 %**; **0 %** of invoices fully exact. These are the honest generalisation numbers; the 98 %+ figures are on layouts the extractor was tuned against.
* 1000-page digital PDF with 795 invoices: 39.3 s, peak 435 MB, no failures.
* Robustness set (22 good and deliberately broken files, real API): 10/10 good files processed, 12/12 bad files refused or failed cleanly with a reason.
* Never verified in the build environment: Docker builds/runs, the real MiniLM model, any real LLM, PaddleOCR, native Windows, real-world invoices.

## Repository layout
```
backend/            FastAPI app (app/), Alembic migrations (app/db/migrations), tests (tests/), Dockerfile, requirements*.txt
  app/api/routes    documents, invoices, quality (validation/duplicates/cross-checks/corrections), search, jobs, dashboard, health
  app/services      ingestion + extractors + OCR, invoices (segmentation/extraction), validation, search
  app/workers       RQ task, crash recovery, worker entry point (python -m app.workers.run)
evaluation/         scripts/ (reproducible measurements) and reports/ (results actually measured, py311 + py313)
docs/               ARCHITECTURE, DATABASE, DEPLOYMENT, SECURITY, FAILURE_MATRIX, PROCESSING, EXTRACTION, VALIDATION, SEARCH, API, FRONTEND, M*_VERIFICATION, audits/, screenshots/
scripts/            dump_endpoints.py, dump_schema.py (generated docs), seed_demo_data.py (synthetic demo upload), package_zip.py (release ZIP), video/ (walkthrough recorder)
docker-compose.yml  db (pgvector), redis, api, worker, frontend (localhost only, no login; Docker NOT verified, see docs/DEPLOYMENT.md)          .env.example  every setting, documented
frontend/           Next.js 16 app (src/app pages + API proxy, src/components, test/, e2e/live_e2e.py)
```

## Run it locally

### Recommended on Windows: WSL2 (Ubuntu) - the same commands that were tested
1. In PowerShell (admin): `wsl --install -d Ubuntu`, reboot, open "Ubuntu". Unzip the project **inside the Linux filesystem** (e.g. `~/docdocs-ai`), not under `/mnt/c` (much slower, and file watching breaks). Replace `<you>` and the ZIP name with yours:
```bash
sudo apt update && sudo apt install -y unzip
cd ~ && unzip /mnt/c/Users/<you>/Downloads/docdocs-ai-m7-*.zip      # creates ~/docdocs-ai (with .git history)
cd ~/docdocs-ai && git log --oneline | head -3
```
2. Install the system packages:
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip postgresql postgresql-contrib redis-server tesseract-ocr tesseract-ocr-eng tesseract-ocr-osd
sudo apt install -y postgresql-16-pgvector      # package name follows your PostgreSQL major version (see: psql --version)
sudo service postgresql start && sudo service redis-server start
```
3. Create the database (user `docai`, password `docai` is only for local development):
```bash
sudo -u postgres psql -c "CREATE USER docai WITH PASSWORD 'docai' CREATEDB;"
sudo -u postgres psql -c "CREATE DATABASE docai OWNER docai;"
sudo -u postgres psql -d template1 -c "CREATE EXTENSION IF NOT EXISTS vector;"   # lets every new database (incl. the test one) use pgvector
```
4. Python environment (3.11, 3.12 or 3.13):
```bash
cd ~/docdocs-ai/backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
```
5. Configuration (never commit real keys; `.env` is git-ignored):
```bash
cd ~/docdocs-ai && cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(32))"      # paste the output after API_KEY= in .env
```
   For a local run without semantic search set `EMBEDDING_PROVIDER=none` in `.env` (otherwise the API says "semantic search unavailable" until you install the model; keyword search works either way).
6. Migrate and start (three terminals, each: `cd ~/docdocs-ai/backend && . .venv/bin/activate`, and `set -a; . ../.env; set +a` to load `.env`):
```bash
alembic upgrade head                                    # terminal 1, once
uvicorn app.main:app --port 8000                        # terminal 1
python -m app.workers.run                               # terminal 2: the worker (with crash recovery)
```
7. Try it (Swagger UI: http://localhost:8000/docs, click **Authorize** and paste the key):
```bash
curl localhost:8000/health
curl -H "X-API-Key: $API_KEY" -F files=@some_invoice.pdf -F files=@sheet.xlsx localhost:8000/api/v1/documents
curl -H "X-API-Key: $API_KEY" "localhost:8000/api/v1/documents/<id>/status"
curl -H "X-API-Key: $API_KEY" "localhost:8000/api/v1/search/keyword?q=cement"
curl -H "X-API-Key: $API_KEY" "localhost:8000/api/v1/dashboard"
```

### The web app (frontend)
8. Install Node.js 22 in the same WSL2 Ubuntu (any Node >= 20.9 should work; 22 was tested):
```bash
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs && node -v && npm -v
```
9. Configure the frontend. The API key lives **only on the frontend server**; it is the same value as `API_KEY` in the backend `.env`:
```bash
cd ~/docdocs-ai/frontend
cp .env.example .env.local          # then edit .env.local: API_KEY=<the same key>, BACKEND_URL=http://127.0.0.1:8000
npm ci
```
10. Start it (a fourth terminal; the backend API and the worker from steps 6 must be running):
```bash
npm run dev                          # development with hot reload
# or the production build:
npm run build && npm start           # http://localhost:3000
```
Open **http://localhost:3000** in the Windows browser (WSL2 forwards localhost). Upload invoices on the *Upload* page, or load the synthetic demo set:
```bash
cd ~/docdocs-ai/backend && . .venv/bin/activate && set -a; . ../.env; set +a
PYTHONPATH=. python ../scripts/seed_demo_data.py        # uploads 7 fictional files through the API and waits for the worker
```
If the pages show "The backend API is not reachable" check that uvicorn is running on `BACKEND_URL`; "server_misconfigured" means `API_KEY` is missing in `frontend/.env.local`. Details: `docs/FRONTEND.md`.

### Optional: semantic search (local all-MiniLM-L6-v2)
```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-semantic.txt
# set EMBEDDING_PROVIDER=sentence-transformers in .env; the model (~90 MB) downloads on first use
curl -X POST -H "X-API-Key: $API_KEY" localhost:8000/api/v1/search/semantic/reindex
curl -H "X-API-Key: $API_KEY" localhost:8000/api/v1/search/status        # available? which model? how many indexed?
curl -H "X-API-Key: $API_KEY" "localhost:8000/api/v1/search/semantic?q=building+materials"
```
This path was never executed by the author (no model access in the build environment); `/search/status` tells you immediately whether it works on your machine.

### Docker Compose (not verified by the author)
```bash
cp .env.example .env     # set API_KEY
docker compose up --build        # db (pgvector), redis, api (runs migrations), worker
# with semantic search: docker compose build --build-arg INSTALL_SEMANTIC=true && docker compose up
```
The compose file and Dockerfile were written but **could not be built or run** in the environment where this was developed. Treat them as untested.

### Native Windows (not verified)
PostgreSQL (EDB installer + the pgvector Windows build), Memurai/Redis, and Tesseract (UB Mannheim installer) are required; RQ's default worker uses `fork`, which Windows lacks, so set `WORKER_SIMPLE=true`. Use WSL2 unless you have a reason not to.

## Tests
Frontend (Vitest + Testing Library, 91 tests; typecheck; production build):
```bash
cd frontend && npm test && npm run typecheck && npm run build
```
Live browser check against the real stack (needs the backend, worker and `npm start` running, **and a clean database** with the demo data; Playwright for Python and Chrome must be installed: `pip install playwright`, and a Chrome binary, see `--chrome`):
```bash
python3 frontend/e2e/live_e2e.py --web http://localhost:3000 --api-key "$API_KEY" --out docs/screenshots
```

### Backend (Python 3.11 and 3.13 were both run)
```bash
cd backend && . .venv/bin/activate
export TEST_DATABASE_URL=postgresql+psycopg://docai:docai@localhost:5432/docai_test
export TEST_ADMIN_DATABASE_URL=postgresql+psycopg://docai:docai@localhost:5432/postgres
export TEST_REDIS_URL=redis://localhost:6379/15      # the default is port 6380; this flushes Redis database 15
python -m pytest -o addopts="" -q -p no:warnings      # ~6-10 minutes: includes real uvicorn + worker processes and OCR
```
Integration tests drop/create the database `docai_test` and flush Redis db 15; they never touch `docai`.
Evaluations: `cd backend && PYTHONPATH=. python ../evaluation/scripts/run_search_eval.py mytag` (also `run_validation_eval.py`, `run_invoice_eval.py`); they write to `evaluation/reports/`.

## Configuration
All settings are environment variables (see `.env.example`). `API_KEY` is required (>= 16 chars, placeholders rejected); LLM keys are read only from the environment and never logged.
The default extractor is rule-based and needs no key.

## Known limitations (summary; each doc has its own list)
* The web app has no login: it holds the API key on the server and trusts whoever can reach it (use it on localhost or behind your own authentication). "Reviewer" on corrections is a caller-supplied label. Frontend tested in Chrome desktop/tablet widths only.
* Semantic search with the real model, Docker, PaddleOCR and native Windows are unverified. Evaluation data is synthetic; labels were written by the same author as the code.
* Keyword search: no stemming, synonyms or typo tolerance.  Cross-currency amounts are never converted.
* See `docs/PROCESSING.md`, `docs/SEARCH.md`, `docs/VALIDATION.md`, `docs/EXTRACTION.md`, `docs/FRONTEND.md`.
