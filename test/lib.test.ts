import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, api, qs } from "@/lib/api";
import { fmtBytes, fmtDecimal, fmtMoney, relativeTime, splitSnippet, validateFile } from "@/lib/format";
import { diffCorrections, originOf } from "@/lib/invoice";
import type { InvoiceDetail } from "@/lib/types";

import { errorResponse, invoice, mockBackend } from "./helpers";

afterEach(() => vi.unstubAllGlobals());

describe("format helpers", () => {
  it("trims decimals for display without rounding", () => {
    expect(fmtDecimal("120.0000")).toBe("120.00");
    expect(fmtDecimal("1052.5000")).toBe("1052.50");
    expect(fmtDecimal("0.1250")).toBe("0.125");
    expect(fmtDecimal("2.0000", 0)).toBe("2");
    expect(fmtDecimal("2.5000", 0)).toBe("2.5");
    expect(fmtDecimal("abc")).toBe("abc");
    expect(fmtDecimal(null)).toBe("—");
  });
  it("formats money with currency", () => { expect(fmtMoney("143.0000", "USD")).toBe("143.00 USD"); expect(fmtMoney(null, "USD")).toBe("—"); });
  it("validates files like the backend", () => {
    expect(validateFile({ name: "a.PDF", size: 10 })).toBeNull();
    for (const n of ["a.pdf", "a.jpg", "a.jpeg", "a.png", "a.tif", "a.tiff", "a.xlsx", "a.xls", "a.csv"]) expect(validateFile({ name: n, size: 1 })).toBeNull();
    expect(validateFile({ name: "a.txt", size: 10 })).toMatch(/Unsupported/);
    expect(validateFile({ name: "a.pdf", size: 0 })).toMatch(/empty/);
    expect(validateFile({ name: "a.pdf", size: 101 * 1024 * 1024 })).toMatch(/larger than/);
    expect(validateFile({ name: "noext", size: 5 })).toMatch(/Unsupported/);
  });
  it("splits search snippets on [[ ]] markers", () => {
    expect(splitSnippet("a [[hit]] b")).toEqual([{ text: "a ", hit: false }, { text: "hit", hit: true }, { text: " b", hit: false }]);
  });
  it("formats sizes and relative times", () => {
    expect(fmtBytes(512)).toBe("512 B"); expect(fmtBytes(2048)).toBe("2.0 KB"); expect(fmtBytes(5 * 1024 * 1024)).toBe("5.0 MB");
    const now = Date.parse("2026-12-01T12:00:00Z");
    expect(relativeTime("2026-12-01T11:59:50Z", now)).toBe("just now"); expect(relativeTime("2026-12-01T11:30:00Z", now)).toBe("30 min ago"); expect(relativeTime("2026-11-29T12:00:00Z", now)).toBe("2 d ago");
  });
});

describe("api client", () => {
  it("builds query strings and skips empty values", () => { expect(qs({ a: 1, b: "", c: null, d: undefined, e: false, f: "x y" })).toBe("?a=1&e=false&f=x+y"); expect(qs()).toBe(""); });
  it("sends requests to the same-origin proxy only", async () => {
    const m = mockBackend({ "GET api/v1/stats": { total_documents: 1 } });
    await api("api/v1/stats", { params: { page: 2 } });
    expect(String(m.fn.mock.calls[0][0])).toBe("/api/proxy/api/v1/stats?page=2");
    expect(JSON.stringify(m.fn.mock.calls[0][1] ?? {})).not.toMatch(/api-key/i);
  });
  it("maps a plain error detail", async () => {
    mockBackend({ "GET api/v1/x": () => errorResponse(404, "Document not found", "not_found") });
    await expect(api("api/v1/x")).rejects.toMatchObject({ status: 404, code: "not_found", message: "Document not found", requestId: "req-123" });
  });
  it("maps FastAPI validation errors to readable text", async () => {
    mockBackend({ "GET api/v1/x": () => errorResponse(422, [{ loc: ["query", "page_size"], msg: "Input should be less than or equal to 100", type: "x" }], "validation_error") });
    const e = (await api("api/v1/x").catch((x) => x)) as ApiError;
    expect(e.message).toBe("page_size: Input should be less than or equal to 100");
  });
  it("maps structured service errors with per-field messages", async () => {
    mockBackend({ "POST api/v1/y": () => errorResponse(422, { message: "Invalid corrections.", errors: [{ field: "total", message: "not a valid amount" }] }) });
    const e = (await api("api/v1/y", { method: "POST", json: {} }).catch((x) => x)) as ApiError;
    expect(e.message).toContain("Invalid corrections."); expect(e.message).toContain("total: not a valid amount"); expect(e.fields?.[0]).toMatchObject({ field: "total" });
  });
  it("flags 503 as unavailable and survives non-JSON bodies", async () => {
    mockBackend({ "GET api/v1/z": () => new Response("<html>bad gateway</html>", { status: 503 }) });
    const e = (await api("api/v1/z").catch((x) => x)) as ApiError;
    expect(e.unavailable).toBe(true); expect(e.message).toBe("Request failed (HTTP 503)");
  });
  it("turns network failures into a clear ApiError", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("failed"); }));
    await expect(api("api/v1/x")).rejects.toMatchObject({ status: 0, code: "network_error" });
  });
});

describe("invoice correction logic", () => {
  const inv = invoice() as unknown as InvoiceDetail;
  const header = { invoice_number: "INV-1", invoice_date: "2026-03-15", supplier_name: "Acme Trading Ltd", customer_name: "Beta Corp", subtotal: "130.0000", tax: "13.0000", total: "143.0000", currency: "USD" };
  it("sends only changed fields", () => {
    expect(diffCorrections(inv, header, {})).toEqual([]);
    expect(diffCorrections(inv, { ...header, total: "150.00", customer_name: "  " }, { "line_items[1].amount": "25.00", "line_items[1].description": "Bolts" })).toEqual([
      { field: "customer_name", value: null }, { field: "total", value: "150.00" }, { field: "line_items[1].amount", value: "25.00" }]);
  });
  it("classifies origin of values", () => {
    expect(originOf("total", new Set(["total"]), false, "1")).toBe("corrected");
    expect(originOf("total", new Set(), true, "1")).toBe("corrected");
    expect(originOf("total", new Set(), false, "1")).toBe("ai");
    expect(originOf("tax", new Set(), false, null)).toBe("not_found");
  });
});

describe("source references", () => {
  it("shows where on the page a value was found when a bounding box is stored", async () => {
    const { sourceText } = await import("@/components/InvoiceBits");
    expect(sourceText({ page: 2, bbox: [0.1, 0.341, 0.9, 0.372] })).toBe("page 2, 34–37% down the page");
    expect(sourceText({ page: 1 })).toBe("page 1");
    expect(sourceText({ manual_correction: true })).toBe("manual correction");
    expect(sourceText({ page: 1, bbox: "bad" })).toBe("page 1");
  });
});
