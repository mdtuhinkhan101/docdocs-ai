# Security (Milestones 7-9)

## Read this first: the app has no login and is for localhost only
The web app has **no user accounts**. The server-side proxy adds the API key to every request, so **anyone who can open the frontend can use the whole API**: upload, read, correct, search. That is acceptable for one person on one computer and is not acceptable on a network. Therefore:
* Compose publishes ports only on `127.0.0.1`. Do not change that to `0.0.0.0` or put the app on the internet without adding authentication (for example a reverse proxy with login, or SSO) in front of it.
* No frontend login was added, by decision. A login would be the first thing to add for a real deployment.
* Corrections are recorded with a `corrected_by` text supplied by the caller: it is a label, not a verified identity.

## What each protection does (plain language)
| Protection | What it stops | Where |
|---|---|---|
| **API key** (`X-API-Key`, constant-time compare) | Strangers calling the API | `core/security.py` |
| **Rate limiting** | One client flooding the server, or guessing keys. 300 requests/min, 20 uploads/min, 10 wrong keys/min per client; the answer is HTTP 429 with `Retry-After` | `core/ratelimit.py` |
| **Zip-bomb protection** | A 100 KB `.xlsx` that unpacks to 50 GB and fills the disk or memory. We read the zip's table of contents (no unzipping) and refuse too many parts, too big a total, a part that grows more than 200x, hidden `../` paths, duplicate names, overlapping parts, encrypted parts | `file_validation.py` |
| **XML bomb protection** | "Billion laughs": a few hundred bytes of XML whose nested definitions expand to gigabytes. `defusedxml` makes the reader refuse them | `requirements.txt` |
| **Image bomb protection** | A PNG that is 100,000 x 100,000 pixels of nothing. The size is read from the header and refused before decoding | `check_image_safety` |
| **Content checks** | A `.exe` renamed `.pdf`: extension allow-list plus the file's real first bytes; random server-side file names (no path tricks) | `file_validation.py`, `storage.py` |
| **Security headers (API)** | Browsers caching or sniffing API answers, framing | `ratelimit.py` |
| **Security headers (frontend)** | A Content-Security-Policy limits where scripts, images and connections may come from (stops injected scripts), `frame-ancestors 'none'` blocks clickjacking, `nosniff`, `no-referrer`, a locked-down `Permissions-Policy` | `frontend/src/lib/security.ts` |
| **Proxy allow-list and CSRF check** | The browser can only reach `/health` and `/api/v1/**`; cross-site writes are refused | `frontend/src/lib/proxy.ts` |
| **Secrets only in the environment** | Keys in code or the browser. `API_KEY` is read by the server-side proxy, never a `NEXT_PUBLIC_` variable; the LLM key is a `SecretStr` and never logged | `config.py` |

## Honest limits and trade-offs
* **CSP allows inline scripts** (`script-src 'unsafe-inline'`). Next.js writes inline scripts into each page; a strict nonce-based policy would force every page to render on every request. The remaining directives still apply and React escapes all text, but this is weaker than a nonce policy.
* **HSTS** is sent but browsers ignore it over plain `http://localhost`; it only matters once the app is served over HTTPS.
* **Rate limiting is per client address.** Behind the frontend proxy every browser looks like the proxy, so all browsers share one bucket (fine for one user). Set `TRUST_PROXY_HEADERS=true` only if a reverse proxy you control sets `X-Forwarded-For`; otherwise a client could invent addresses.
* **A locked-out client includes its legitimate key.** After 10 wrong keys from one address, that address gets 429 for the rest of the minute, even with the right key. That is the cost of stopping key guessing.
* **Fail open:** if Redis is down the limiter allows requests (and logs a warning) rather than taking the API down.
* **Fixed windows** (not sliding): a client can send up to twice the limit around a window boundary.
* The upload size limit applies per file and per request; there is no per-user storage quota.
* PDFs are parsed by PyMuPDF and Tesseract is run on scans: a parser bug in those libraries would be reachable by an uploaded file. They run in the worker, not in the API process; there is no sandbox beyond the container's non-root user.
* The `/docs` Swagger page is on by default (`DOCS_ENABLED=false` hides it) and loads its scripts from a CDN, so it is outside the frontend's CSP.

## Audit results (run during Milestone 9; raw output in `docs/audits/`)
| Check | Command | Result |
|---|---|---|
| Python dependencies | `pip-audit -r requirements.txt -r requirements-semantic.txt` and `-r requirements-dev.txt` | No known vulnerabilities |
| Installed environment | `pip-audit` (85 packages) | 0 vulnerabilities |
| Frontend dependencies | `npm audit` (204 packages, including dev) and `--omit=dev` | 0 vulnerabilities |
| Python static analysis | `bandit -r app` (7,144 lines) | First run: 3 low-severity findings (two `assert`s, one silent `except`), fixed; now 0 findings |
| Live headers | Chrome loaded all 9 pages against the production build | 0 CSP violations; embedding in an `<iframe>` was blocked |

**Re-run in the final phase (2026-12-03):** `pip-audit` on `requirements.txt` + `requirements-semantic.txt` (102 packages), on `requirements-dev.txt` (61) and on the installed environment (94): 0 vulnerabilities each; `npm audit` (215 packages): 0; `bandit` (7,147 lines): 0 findings. Outputs: `docs/audits/final-*.json`.

A clean audit means "no *known* vulnerability in the advisory databases on the date of the run" (`docs/audits/AUDIT_DATE.txt`), not that the code is free of vulnerabilities. Re-run both audits before any real deployment. Not done: container image scanning (no images could be built), penetration testing, dynamic scanning.

## Security review of the frontend proxy
Reviewed `frontend/src/app/api/proxy/[...path]/route.ts` and `src/lib/proxy.ts`:
* Only `/health`, `/health/live` and `/api/v1/**` are forwarded; `..`, backslashes, `%`, `?`, `#` and empty segments are refused (tested). The backend URL is fixed by `BACKEND_URL`, so a request cannot choose another host (no server-side request forgery through the path).
* Requests carry only four whitelisted headers; the browser can never supply `X-API-Key` (tested). Response headers are filtered (cookies and server banners are not relayed).
* Non-GET requests with a foreign `Origin` get 403 (basic CSRF defence). Requests without `Origin` (curl) pass, which is normal for non-browser clients.
* `x-user` is forwarded but the backend ignores it: harmless today; do not start trusting it without authentication.
* Redirects are not followed (`redirect: "manual"`); the upstream call times out after 120 s.
