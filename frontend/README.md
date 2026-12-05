# DocDocs AI: frontend

Next.js 16 / TypeScript / Tailwind app for the DocDocs AI backend. Full documentation: [`../docs/FRONTEND.md`](../docs/FRONTEND.md); setup: [`../README.md`](../README.md).

```bash
cp .env.example .env.local    # set API_KEY (same as the backend) and BACKEND_URL; server-side only, never NEXT_PUBLIC_
npm ci
npm run dev                   # http://localhost:3000
npm test                      # 89 tests
npm run build && npm start
```
The browser only talks to `/api/proxy/*`; the Next.js server adds the `X-API-Key` header.
