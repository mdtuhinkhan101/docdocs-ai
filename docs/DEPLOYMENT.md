# Deployment (localhost only)

**This system has no login. Run it on your own computer only.** Compose binds every published port to `127.0.0.1`. Do not expose it to a network or the internet (see `SECURITY.md`).

## Honest status of Docker
**Docker was NOT verified.** In the build environment the Docker daemon could be started, but every image pull was refused by the network proxy, for example:
`failed to resolve source metadata for docker.io/library/python:3.11-slim ... Forbidden (agent proxy: no rule ...)` and the same for `node:22-alpine`. So no image was built and `docker compose up` was never run.

**Final-phase re-check (2026-12-03):** the registries (`registry-1.docker.io`, `mirror.gcr.io`, `ghcr.io`, `public.ecr.aws`) still answer `403 Forbidden (agent proxy: no rule or network setting allows this host)`. Docker therefore remains **unverified**.

What *was* checked:
* `docker compose config -q` accepts `docker-compose.yml` (syntax and variable interpolation).
* The exact commands used by the health checks were run natively: the API probe (`/health/live`), the worker probe (`python -m app.workers.healthcheck`: exit 0 with a live worker, exit 1 after it was stopped) and the frontend probe against the production **standalone** Next.js server.
* The frontend standalone build (what the Dockerfile copies) served pages with the right security headers and proxied to the live backend.

Not checked: that the images build, that the non-root users can write where they need to, that `depends_on: service_healthy` orders start-up as intended, restart policies, image sizes. Expect to fix small things on the first real `docker compose up --build`.

## Run (on your computer, with Docker installed)
```
cp .env.example .env        # set API_KEY to a long random value; set POSTGRES_PASSWORD
docker compose up --build
```
Open http://localhost:3000. API docs: http://localhost:8000/docs.

## Services
| Service | Image | Port (host side) | Health check | Starts after |
|---|---|---|---|---|
| `db` | pgvector/pgvector:pg16 | 127.0.0.1:5432 | `pg_isready` | |
| `redis` | redis:7-alpine | 127.0.0.1:6379 | `redis-cli ping` | |
| `api` | `backend/Dockerfile` (runs migrations, then uvicorn) | 127.0.0.1:8000 | `GET /health/live` | db, redis healthy |
| `worker` | `backend/Dockerfile` | none | `python -m app.workers.healthcheck` (a registered worker for this host with a heartbeat under 90 s old) | api healthy |
| `frontend` | `frontend/Dockerfile` (3 stages, Next.js standalone, non-root) | 127.0.0.1:3000 | fetches `/` | api healthy |

## Settings that matter
`API_KEY` (shared by backend and the frontend's server side only, never sent to the browser), `BACKEND_URL` (frontend to API, `http://api:8000` inside compose), the rate-limit and zip-limit variables in `.env.example`, `TRUST_PROXY_HEADERS` (leave `false`), `DOCS_ENABLED`.

## Without Docker (what was actually tested)
See README "Setup": PostgreSQL 16 + pgvector, Redis, `alembic upgrade head`, `uvicorn`, `python -m app.workers.run`, `npm run build && npm start`.

## Backups and data
Uploaded files live in the `uploads` volume and rows in the `pgdata` volume. Nothing is backed up automatically.
