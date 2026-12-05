// @vitest-environment node
import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GET, PATCH, POST } from "@/app/api/proxy/[...path]/route";
import { isAllowedPath, isSameOrigin, upstreamUrl } from "@/lib/proxy";

const SECRET = "super-secret-api-key-123456";
const ctx = (path: string[]) => ({ params: Promise.resolve({ path }) });

describe("proxy path allow-list", () => {
  it("allows the documented API surface only", () => {
    expect(isAllowedPath(["api", "v1", "documents"], "GET")).toBe(true);
    expect(isAllowedPath(["api", "v1", "documents", "abc", "status"], "GET")).toBe(true);
    expect(isAllowedPath(["health"], "GET")).toBe(true);
    expect(isAllowedPath(["health", "live"], "GET")).toBe(true);
  });
  it.each([
    [["openapi.json"]], [["docs"]], [[]], [["api"]], [["api", "v1"]], [["api", "v2", "x"]], [["api", "v1", "..", "..", "openapi.json"]],
    [["api", "v1", "a%2f..%2fb"]], [["health", "x"]], [["api", "v1", "a\\b"]],
  ])("rejects %j", (path) => expect(isAllowedPath(path, "GET")).toBe(false));
  it("does not allow writes on /health", () => expect(isAllowedPath(["health"], "POST")).toBe(false));
  it("builds the upstream URL with encoded segments and the query", () => {
    process.env.BACKEND_URL = "http://backend:8000/";
    expect(upstreamUrl(["api", "v1", "documents"], "?page=2&q=a%20b")).toBe("http://backend:8000/api/v1/documents?page=2&q=a%20b");
  });
});

describe("same-origin check", () => {
  it("accepts matching origin, missing origin; rejects foreign origin", () => {
    expect(isSameOrigin(new Headers({ origin: "http://localhost:3000", host: "localhost:3000" }))).toBe(true);
    expect(isSameOrigin(new Headers({ host: "localhost:3000" }))).toBe(true);
    expect(isSameOrigin(new Headers({ origin: "http://evil.example", host: "localhost:3000" }))).toBe(false);
    expect(isSameOrigin(new Headers({ origin: "not a url", host: "localhost:3000" }))).toBe(false);
  });
});

describe("proxy route handler", () => {
  let upstream: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    process.env.API_KEY = SECRET;
    process.env.BACKEND_URL = "http://backend:8000";
    upstream = vi.fn(async () => new Response(JSON.stringify({ ok: true }), { status: 200, headers: { "content-type": "application/json", "x-request-id": "abc", "set-cookie": "leak=1", server: "uvicorn" } }));
    vi.stubGlobal("fetch", upstream);
  });
  afterEach(() => { vi.unstubAllGlobals(); delete process.env.API_KEY; });

  const req = (path: string, init: ConstructorParameters<typeof NextRequest>[1] = {}) => new NextRequest(`http://localhost:3000/api/proxy/${path}`, init);

  it("adds the API key server-side and forwards the query string", async () => {
    const res = await GET(req("api/v1/documents?page=2&status=failed"), ctx(["api", "v1", "documents"]));
    expect(res.status).toBe(200);
    const [url, init] = upstream.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://backend:8000/api/v1/documents?page=2&status=failed");
    expect((init.headers as Headers).get("X-API-Key")).toBe(SECRET);
  });
  it("never lets a browser-supplied key through and never echoes the key back", async () => {
    const res = await GET(req("api/v1/stats", { headers: { "X-API-Key": "attacker" } }), ctx(["api", "v1", "stats"]));
    const [, init] = upstream.mock.calls[0] as [string, RequestInit];
    expect((init.headers as Headers).get("X-API-Key")).toBe(SECRET);
    expect(JSON.stringify([...res.headers.entries()])).not.toContain(SECRET);
    expect(await res.text()).not.toContain(SECRET);
  });
  it("passes only a safe subset of response headers", async () => {
    const res = await GET(req("api/v1/stats"), ctx(["api", "v1", "stats"]));
    expect(res.headers.get("x-request-id")).toBe("abc");
    expect(res.headers.get("set-cookie")).toBeNull();
    expect(res.headers.get("server")).toBeNull();
  });
  it("relays backend errors unchanged (status and body)", async () => {
    upstream.mockResolvedValueOnce(new Response(JSON.stringify({ detail: "nope", code: "not_found" }), { status: 404, headers: { "content-type": "application/json" } }));
    const res = await GET(req("api/v1/documents/x"), ctx(["api", "v1", "documents", "x"]));
    expect(res.status).toBe(404);
    expect(await res.json()).toMatchObject({ detail: "nope" });
  });
  it("relays a rate-limit answer (429) with its Retry-After header", async () => {
    upstream.mockResolvedValueOnce(new Response(JSON.stringify({ detail: "Too many requests. Try again in 12 seconds.", code: "rate_limited" }), { status: 429, headers: { "content-type": "application/json", "retry-after": "12", "x-ratelimit-remaining": "0" } }));
    const res = await GET(req("api/v1/documents"), ctx(["api", "v1", "documents"]));
    expect(res.status).toBe(429);
    expect(res.headers.get("retry-after")).toBe("12");
    expect(await res.json()).toMatchObject({ code: "rate_limited" });
  });
  it("health does not need or receive the key", async () => {
    delete process.env.API_KEY;
    const res = await GET(req("health"), ctx(["health"]));
    expect(res.status).toBe(200);
    expect((upstream.mock.calls[0][1] as RequestInit).headers && ((upstream.mock.calls[0][1] as RequestInit).headers as Headers).has("X-API-Key")).toBe(false);
  });
  it("returns a clear 500 when the server has no API_KEY", async () => {
    delete process.env.API_KEY;
    const res = await GET(req("api/v1/stats"), ctx(["api", "v1", "stats"]));
    expect(res.status).toBe(500);
    expect((await res.json()).code).toBe("server_misconfigured");
    expect(upstream).not.toHaveBeenCalled();
  });
  it("blocks cross-origin writes and unknown paths without calling the backend", async () => {
    const bad = await POST(req("api/v1/jobs/recover", { method: "POST", headers: { origin: "http://evil.example" } }), ctx(["api", "v1", "jobs", "recover"]));
    expect(bad.status).toBe(403);
    const unknown = await GET(req("openapi.json"), ctx(["openapi.json"]));
    expect(unknown.status).toBe(404);
    expect(upstream).not.toHaveBeenCalled();
  });
  it("forwards JSON bodies of writes", async () => {
    const res = await PATCH(req("api/v1/duplicates/1", { method: "PATCH", headers: { "content-type": "application/json", origin: "http://localhost:3000", host: "localhost:3000" }, body: JSON.stringify({ status: "dismissed" }) }), ctx(["api", "v1", "duplicates", "1"]));
    expect(res.status).toBe(200);
    expect((upstream.mock.calls[0][1] as RequestInit).method).toBe("PATCH");
  });
  it("answers 502 when the backend is unreachable", async () => {
    upstream.mockRejectedValueOnce(new Error("ECONNREFUSED"));
    const res = await GET(req("api/v1/stats"), ctx(["api", "v1", "stats"]));
    expect(res.status).toBe(502);
    expect((await res.json()).code).toBe("backend_unreachable");
  });
});
