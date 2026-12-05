import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { useSyncExternalStore } from "react";
import { SWRConfig } from "swr";
import { vi } from "vitest";

/** Test double for the backend: a table of "METHOD /path" -> response. It exists only in tests; the app never contains mock data. */
export interface Call { method: string; path: string; query: URLSearchParams; body: unknown }
export const HANG = Symbol("hang");
type Handler = unknown | ((call: Call) => unknown | Response);

export function mockBackend(routes: Record<string, Handler>) {
  const calls: Call[] = [];
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), "http://localhost");
    const method = (init?.method ?? "GET").toUpperCase();
    const path = url.pathname.replace("/api/proxy/", "");
    let body: unknown = undefined;
    if (typeof init?.body === "string") body = JSON.parse(init.body);
    const call = { method, path, query: url.searchParams, body };
    calls.push(call);
    const key = Object.keys(routes).find((k) => k === `${method} ${path}`) ?? Object.keys(routes).find((k) => k.endsWith("*") && `${method} ${path}`.startsWith(k.slice(0, -1)));
    if (!key) return new Response(JSON.stringify({ detail: `no mock for ${method} ${path}`, code: "not_found" }), { status: 404 });
    const h = routes[key];
    const out = typeof h === "function" ? (h as (c: Call) => unknown)(call) : h;
    if (out === HANG) return new Promise<Response>(() => undefined);
    if (out instanceof Response) return out;
    return new Response(JSON.stringify(out), { status: 200, headers: { "content-type": "application/json" } });
  });
  vi.stubGlobal("fetch", fn);
  return { calls, fn, find: (method: string, path: string) => calls.filter((c) => c.method === method && c.path === path) };
}

export const errorResponse = (status: number, detail: unknown, code = "error") => new Response(JSON.stringify({ detail, code, request_id: "req-123" }), { status, headers: { "content-type": "application/json" } });
export const page = <T,>(items: T[], extra: Partial<{ total: number; page: number; page_size: number; pages: number }> = {}) => ({ items, total: items.length, page: 1, page_size: 15, pages: items.length ? 1 : 0, ...extra });

/** Minimal stand-in for next/navigation backed by a mutable URL, so URL-driven filters can be tested. */
const nav = { search: "", pathname: "/", listeners: new Set<() => void>() };
export function setUrl(pathname: string, search = "") { nav.pathname = pathname; nav.search = search; nav.listeners.forEach((l) => l()); }
export const navigationMock = {
  useSearchParams: () => { const s = useSyncExternalStore((cb) => { nav.listeners.add(cb); return () => nav.listeners.delete(cb); }, () => nav.search, () => nav.search); return new URLSearchParams(s); },
  usePathname: () => nav.pathname,
  useRouter: () => ({ replace: (url: string) => { const [p, q = ""] = url.split("?"); nav.pathname = p; nav.search = q; nav.listeners.forEach((l) => l()); }, push: vi.fn(), back: vi.fn() }),
};

export function renderApp(ui: ReactElement) {
  return render(<SWRConfig value={{ provider: () => new Map(), dedupingInterval: 0 }}>{ui}</SWRConfig>);
}

export const doc = (over: Record<string, unknown> = {}) => ({ id: "d1", original_name: "invoice-a.pdf", file_type: "pdf", size_bytes: 2048, sha256: "ab".repeat(32), page_count: 2, pages_done: 2, status: "completed", attempts: 1, error_message: null, created_at: "2026-12-01T10:00:00Z", updated_at: "2026-12-01T10:01:00Z", ...over });

export const invoice = (over: Record<string, unknown> = {}) => ({
  id: "i1", document_id: "d1", is_current: true, page_start: 1, page_end: 1, sheet_name: null, segment_confidence: 0.9, boundary_uncertain: false,
  invoice_number: "INV-1", invoice_date: "2026-03-15", supplier_name: "Acme Trading Ltd", customer_name: "Beta Corp", subtotal: "130.0000", tax: "13.0000", total: "143.0000", currency: "USD",
  field_confidence: { invoice_number: { confidence: 0.9 }, supplier_name: { confidence: 0.7 }, total: { confidence: 0.9 } }, field_sources: { invoice_number: { page: 1 } },
  extraction_provider: "rule_based", review_status: "needs_review", review_reasons: [{ code: "low_confidence", field: "supplier_name", detail: "confidence 0.70" }],
  line_items: [{ position: 1, description: "Bolts", quantity: "2.0000", unit_price: "10.0000", amount: "20.0000", confidence: 0.9, source_ref: { page: 1 } }],
  segmentation_signals: {}, original_extraction: { provider: "rule_based", fields: { total: { value: "143.0000" }, supplier_name: { value: "Acme Trading Ltd" } }, line_items: [{ position: 1, description: "Bolts", quantity: "2.0000", unit_price: "10.0000", amount: "20.0000" }] },
  ...over,
});
