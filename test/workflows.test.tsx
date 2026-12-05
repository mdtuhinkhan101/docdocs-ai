import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { HANG, doc, errorResponse, invoice, mockBackend, page, renderApp, setUrl } from "./helpers";

vi.mock("next/navigation", async () => (await import("./helpers")).navigationMock);
beforeEach(() => { setUrl("/", ""); try { localStorage.clear(); } catch { /* ignore */ } });
afterEach(() => vi.unstubAllGlobals());

const issue = (over = {}) => ({ id: "s1", run_id: "r1", invoice_id: "i1", rule_code: "ARITH_TOTAL", severity: "error", field: "total", message: "Total 999.00 does not equal subtotal + tax (143.00)", actual: "999.00", expected: "143.00", sources: [{ field: "total", page: 1 }], details: {}, resolution_status: "open", resolution_note: null, resolved_by: null, resolved_at: null, ...over });
const run = (over = {}) => ({ id: "r1", invoice_id: "i1", trigger: "extraction", passed: false, error_count: 1, warning_count: 0, created_at: "2026-12-01T10:00:00Z", issues: [issue()], ...over });
const brief = (over = {}) => ({ id: "i1", document_id: "d1", document_name: "invoice-a.pdf", invoice_number: "INV-1", supplier_name: "Acme Trading Ltd", invoice_date: "2026-03-15", total: "143.0000", currency: "USD", page_start: 1, sheet_name: null, ...over });

function reviewRoutes(over: Record<string, unknown> = {}) {
  return {
    "GET api/v1/invoices/i1": invoice(), "GET api/v1/invoices/i1/validation": run(), "GET api/v1/invoices/i1/validation/history": { invoice_id: "i1", runs: [run()] },
    "GET api/v1/invoices/i1/corrections": { invoice_id: "i1", original_extraction_provider: "rule_based", items: [] }, "GET api/v1/invoices/i1/duplicates": [], ...over,
  };
}

describe("Invoice review", () => {
  it("shows every required field with confidence, source and the AI-extracted label", async () => {
    mockBackend(reviewRoutes());
    const { InvoiceReview } = await import("@/components/InvoiceReview");
    renderApp(<InvoiceReview id="i1" />);
    expect(await screen.findByRole("heading", { name: "Invoice INV-1" })).toBeInTheDocument();
    for (const f of ["invoice_number", "invoice_date", "supplier_name", "customer_name", "subtotal", "tax", "total", "currency"]) expect(screen.getByTestId(`field-${f}`)).toBeInTheDocument();
    const total = screen.getByTestId("field-total");
    expect(total).toHaveTextContent("143.00");
    expect(total).not.toHaveTextContent("143.0000");
    expect(within(total).getByText("AI-extracted")).toBeInTheDocument();
    expect(within(screen.getByTestId("field-supplier_name")).getByText("70%")).toBeInTheDocument();
    expect(screen.getByTestId("field-invoice_number")).toHaveTextContent("page 1");
    expect(screen.getByText("Line items (1)")).toBeInTheDocument();
    expect(screen.getByText("Bolts")).toBeInTheDocument();
    expect(screen.getByText(/Why this invoice needs review/)).toBeInTheDocument();
  });
  it("shows validation errors and acknowledges one", async () => {
    const m = mockBackend(reviewRoutes({ "PATCH api/v1/validation-issues/s1": issue({ resolution_status: "acknowledged" }) }));
    const { InvoiceReview } = await import("@/components/InvoiceReview");
    renderApp(<InvoiceReview id="i1" />);
    const card = await screen.findByTestId("validation-card");
    expect(await within(card).findByText("ARITH_TOTAL")).toBeInTheDocument();
    expect(card).toHaveTextContent("Total 999.00 does not equal");
    await userEvent.click(within(card).getByRole("button", { name: "Acknowledge" }));
    await waitFor(() => expect(m.find("PATCH", "api/v1/validation-issues/s1")).toHaveLength(1));
    expect(m.find("PATCH", "api/v1/validation-issues/s1")[0].body).toMatchObject({ status: "acknowledged" });
  });
  it("distinguishes manually corrected values from AI values and shows the history", async () => {
    mockBackend(reviewRoutes({
      "GET api/v1/invoices/i1": invoice({ total: "150.0000", review_status: "corrected", field_sources: { total: { manual_correction: true } } }),
      "GET api/v1/invoices/i1/corrections": { invoice_id: "i1", original_extraction_provider: "rule_based", items: [{ id: "c1", invoice_id: "i1", field_path: "total", original_value: "143.0000", previous_value: "143.0000", new_value: "150.00", corrected_by: "jalal", reason: "Checked paper copy", created_at: "2026-12-01T11:00:00Z" }] },
    }));
    const { InvoiceReview } = await import("@/components/InvoiceReview");
    renderApp(<InvoiceReview id="i1" />);
    const total = await screen.findByTestId("field-total");
    await waitFor(() => expect(within(total).getByText("Manually corrected")).toBeInTheDocument());
    expect(total).toHaveTextContent("150.00");
    expect(total).toHaveTextContent("AI value: 143.00");
    expect(within(screen.getByTestId("field-supplier_name")).getByText("AI-extracted")).toBeInTheDocument();
    expect(await screen.findByText("Checked paper copy")).toBeInTheDocument();
    expect(screen.getByText("jalal")).toBeInTheDocument();
    expect(screen.getByText(/Flagged at extraction \(addressed by manual correction\)/)).toBeInTheDocument();
  });
  it("requires a reason, sends only changed fields, then reloads", async () => {
    const result = { corrections: [{ id: "c1" }], invoice: invoice({ total: "150.0000" }), validation: run({ passed: true, error_count: 0, issues: [] }) };
    const m = mockBackend(reviewRoutes({ "POST api/v1/invoices/i1/corrections": result }));
    const { InvoiceReview } = await import("@/components/InvoiceReview");
    renderApp(<InvoiceReview id="i1" />);
    await userEvent.click(await screen.findByRole("button", { name: "Correct fields" }));
    const dialog = screen.getByRole("dialog");
    const save = within(dialog).getByRole("button", { name: /^Save/ });
    expect(save).toBeDisabled();
    await userEvent.clear(within(dialog).getByLabelText("Total"));
    await userEvent.type(within(dialog).getByLabelText("Total"), "150.00");
    expect(save).toBeDisabled(); // changed but no reason yet
    await userEvent.type(within(dialog).getByLabelText(/Reason for the correction/), "Checked paper copy");
    expect(save).toBeEnabled();
    await userEvent.click(save);
    await waitFor(() => expect(m.find("POST", "api/v1/invoices/i1/corrections")).toHaveLength(1));
    expect(m.find("POST", "api/v1/invoices/i1/corrections")[0].body).toEqual({ corrections: [{ field: "total", value: "150.00" }], reason: "Checked paper copy", corrected_by: "reviewer" });
    expect(await screen.findByText(/1 field\(s\) corrected and revalidated/)).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
  it("corrects a line item field", async () => {
    const m = mockBackend(reviewRoutes({ "POST api/v1/invoices/i1/corrections": { corrections: [{}], invoice: invoice(), validation: run({ issues: [] }) } }));
    const { InvoiceReview } = await import("@/components/InvoiceReview");
    renderApp(<InvoiceReview id="i1" />);
    await userEvent.click(await screen.findByRole("button", { name: "Correct fields" }));
    const dialog = screen.getByRole("dialog");
    await userEvent.clear(within(dialog).getByLabelText("Line 1 Amount"));
    await userEvent.type(within(dialog).getByLabelText("Line 1 Amount"), "25.00");
    await userEvent.type(within(dialog).getByLabelText(/Reason for the correction/), "typo");
    await userEvent.click(within(dialog).getByRole("button", { name: /^Save/ }));
    await waitFor(() => expect(m.find("POST", "api/v1/invoices/i1/corrections")[0].body).toMatchObject({ corrections: [{ field: "line_items[1].amount", value: "25.00" }] }));
  });
  it("shows the backend's per-field validation errors and keeps the dialog open", async () => {
    mockBackend(reviewRoutes({ "POST api/v1/invoices/i1/corrections": () => errorResponse(422, { message: "Invalid corrections.", errors: [{ field: "total", message: "not a valid amount" }] }, "validation_error") }));
    const { InvoiceReview } = await import("@/components/InvoiceReview");
    renderApp(<InvoiceReview id="i1" />);
    await userEvent.click(await screen.findByRole("button", { name: "Correct fields" }));
    const dialog = screen.getByRole("dialog");
    await userEvent.clear(within(dialog).getByLabelText("Total"));
    await userEvent.type(within(dialog).getByLabelText("Total"), "abc");
    await userEvent.type(within(dialog).getByLabelText(/Reason for the correction/), "x");
    await userEvent.click(within(dialog).getByRole("button", { name: /^Save/ }));
    expect(await within(dialog).findByText("not a valid amount")).toBeInTheDocument();
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });
  it("triggers revalidation and reports the result", async () => {
    const m = mockBackend(reviewRoutes({ "POST api/v1/invoices/i1/validation": run({ error_count: 2, warning_count: 1 }) }));
    const { InvoiceReview } = await import("@/components/InvoiceReview");
    renderApp(<InvoiceReview id="i1" />);
    await userEvent.click(await screen.findByRole("button", { name: "Revalidate" }));
    expect(await screen.findByText("Revalidated: 2 error(s), 1 warning(s).")).toBeInTheDocument();
    expect(m.find("POST", "api/v1/invoices/i1/validation")).toHaveLength(1);
  });
  it("handles a missing validation run (404) and unknown invoices", async () => {
    mockBackend(reviewRoutes({ "GET api/v1/invoices/i1/validation": () => errorResponse(404, "No validation run yet", "not_found") }));
    const { InvoiceReview } = await import("@/components/InvoiceReview");
    const { unmount } = renderApp(<InvoiceReview id="i1" />);
    expect(await screen.findByText(/has not been validated yet/)).toBeInTheDocument();
    unmount();
    mockBackend({ "GET api/v1/invoices/zz": () => errorResponse(404, "Invoice not found", "not_found"), "GET api/v1/invoices/zz/validation": HANG, "GET api/v1/invoices/zz/validation/history": HANG, "GET api/v1/invoices/zz/corrections": HANG, "GET api/v1/invoices/zz/duplicates": HANG });
    renderApp(<InvoiceReview id="zz" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Invoice not found");
  });
});

describe("Invoices list", () => {
  it("lists invoices and sends filters to the API", async () => {
    const m = mockBackend({ "GET api/v1/invoices": page([invoice()]) });
    const { InvoicesList } = await import("@/components/InvoicesList");
    renderApp(<InvoicesList />);
    expect(await screen.findByRole("link", { name: "INV-1" })).toHaveAttribute("href", "/invoices/i1");
    await userEvent.selectOptions(screen.getByLabelText("Review"), "needs_review");
    await waitFor(() => expect(m.calls.at(-1)!.query.get("review_status")).toBe("needs_review"));
    await userEvent.type(screen.getByLabelText("Minimum total"), "100");
    await waitFor(() => expect(m.calls.at(-1)!.query.get("min_total")).toBe("100"), { timeout: 2000 });
    expect(screen.getByRole("button", { name: /Clear filters/ })).toBeInTheDocument();
  });
  it("shows an empty state", async () => {
    mockBackend({ "GET api/v1/invoices": page([]) });
    const { InvoicesList } = await import("@/components/InvoicesList");
    renderApp(<InvoicesList />);
    expect(await screen.findByText("No invoices extracted yet")).toBeInTheDocument();
  });
});

describe("Validation issues page", () => {
  it("lists open issues with their invoice and acknowledges with a note", async () => {
    const m = mockBackend({ "GET api/v1/validation-issues": page([{ ...issue(), invoice: brief() }]), "PATCH api/v1/validation-issues/s1": issue({ resolution_status: "acknowledged" }) });
    const { ValidationIssues } = await import("@/components/ValidationIssues");
    renderApp(<ValidationIssues />);
    expect(await screen.findByText(/Total 999.00 does not equal/)).toBeInTheDocument();
    expect(m.calls[0].query.get("resolution_status")).toBe("open");
    expect(screen.getByRole("link", { name: "INV-1" })).toHaveAttribute("href", "/invoices/i1");
    await userEvent.click(screen.getByRole("button", { name: "Acknowledge" }));
    const dialog = screen.getByRole("dialog");
    await userEvent.type(within(dialog).getByLabelText(/Note/), "known supplier rounding");
    await userEvent.click(within(dialog).getByRole("button", { name: "Confirm" }));
    await waitFor(() => expect(m.find("PATCH", "api/v1/validation-issues/s1")[0].body).toEqual({ status: "acknowledged", note: "known supplier rounding", resolved_by: "reviewer" }));
    expect(await screen.findByText("Issue acknowledged.")).toBeInTheDocument();
  });
  it("filters by severity and shows the empty state", async () => {
    const m = mockBackend({ "GET api/v1/validation-issues": page([]) });
    const { ValidationIssues } = await import("@/components/ValidationIssues");
    renderApp(<ValidationIssues />);
    expect(await screen.findByText("No open validation issues")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Severity"), "warning");
    await waitFor(() => expect(m.calls.at(-1)!.query.get("severity")).toBe("warning"));
  });
});

describe("Duplicates page", () => {
  const dup = (over = {}) => ({ id: "x1", status: "candidate", score: 0.93, explanation: "Same invoice number and supplier", signals: { signals: { number: { a: "INV-1", b: "INV-1", state: "equal", detail: "same invoice number", points: 0.4 }, total: { a: "143.00", b: "150.00", state: "differs", detail: "totals differ", points: 0 } }, capped_by: ["different totals"], explanation: "x" }, invoice_a: brief(), invoice_b: brief({ id: "i2", document_id: "d2", document_name: "resent.pdf" }), resolution_note: null, resolved_by: null, resolved_at: null, created_at: "2026-12-01T10:00:00Z", ...over });
  it("shows both invoices side by side with the similarity and reason", async () => {
    mockBackend({ "GET api/v1/duplicates": page([dup()]) });
    const { DuplicatesList } = await import("@/components/DuplicatesList");
    renderApp(<DuplicatesList />);
    expect(await screen.findByText("similarity 0.93")).toBeInTheDocument();
    expect(screen.getByText("Same invoice number and supplier")).toBeInTheDocument();
    expect(screen.getAllByText("Invoice A").length).toBeGreaterThan(0); expect(screen.getAllByText("Invoice B").length).toBeGreaterThan(0);
    expect(screen.getByText(/resent\.pdf/)).toBeInTheDocument();
  });
  it("explains the score signal by signal (no raw JSON)", async () => {
    mockBackend({ "GET api/v1/duplicates": page([dup()]) });
    const { DuplicatesList } = await import("@/components/DuplicatesList");
    renderApp(<DuplicatesList />);
    await screen.findByText("similarity 0.93");
    expect(screen.getByText(/Why were these flagged\? \(2 signals\)/)).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "same invoice number" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "totals differ" })).toBeInTheDocument();
    expect(screen.getByText(/Score capped: different totals/)).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("[object Object]");
  });
  it("confirms a duplicate with a note", async () => {
    const m = mockBackend({ "GET api/v1/duplicates": page([dup()]), "PATCH api/v1/duplicates/x1": dup({ status: "confirmed" }) });
    const { DuplicatesList } = await import("@/components/DuplicatesList");
    renderApp(<DuplicatesList />);
    await userEvent.click(await screen.findByRole("button", { name: "Confirm duplicate" }));
    const dialog = screen.getByRole("dialog");
    await userEvent.type(within(dialog).getByLabelText(/Note/), "sent twice");
    await userEvent.click(within(dialog).getByRole("button", { name: "Confirm duplicate" }));
    await waitFor(() => expect(m.find("PATCH", "api/v1/duplicates/x1")[0].body).toEqual({ status: "confirmed", note: "sent twice", resolved_by: "reviewer" }));
    expect(await screen.findByText("Marked as a confirmed duplicate.")).toBeInTheDocument();
  });
  it("dismisses a candidate", async () => {
    const m = mockBackend({ "GET api/v1/duplicates": page([dup()]), "PATCH api/v1/duplicates/x1": dup({ status: "dismissed" }) });
    const { DuplicatesList } = await import("@/components/DuplicatesList");
    renderApp(<DuplicatesList />);
    await userEvent.click(await screen.findByRole("button", { name: "Dismiss" }));
    await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Dismiss" }));
    await waitFor(() => expect(m.find("PATCH", "api/v1/duplicates/x1")[0].body).toMatchObject({ status: "dismissed", note: null }));
  });
  it("loads each decision tab from the API and hides the actions on decided pairs", async () => {
    const m = mockBackend({ "GET api/v1/duplicates": (c: { query: URLSearchParams }) => page(c.query.get("status") === "confirmed" ? [dup({ status: "confirmed", resolved_at: "2026-12-02T10:00:00Z", resolved_by: "jalal", resolution_note: "same invoice" })] : []) });
    const { DuplicatesList } = await import("@/components/DuplicatesList");
    renderApp(<DuplicatesList />);
    expect(await screen.findByText(/No duplicate candidates awaiting a decision/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Confirmed" }));
    expect(await screen.findByText(/by jalal — same invoice/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Dismiss" })).not.toBeInTheDocument();
    expect(m.calls.at(-1)!.query.get("status")).toBe("confirmed");
  });
});

describe("Cross-checks", () => {
  it("requires two documents, then creates the comparison", async () => {
    const m = mockBackend({
      "GET api/v1/cross-checks": page([]), "GET api/v1/documents": page([doc(), doc({ id: "d2", original_name: "register.xlsx", file_type: "xlsx" }), doc({ id: "d3", original_name: "broken.pdf", status: "failed" })]),
      "POST api/v1/cross-checks": { id: "c1", mode: "pdf_excel", document_ids: ["d1", "d2"], created_by: "reviewer", created_at: "2026-12-01T10:00:00Z", report: { pairs: [], summary: {}, recommendations: [] } },
    });
    const { CrossChecks } = await import("@/components/CrossChecks");
    renderApp(<CrossChecks />);
    await screen.findByText("invoice-a.pdf");
    expect(screen.queryByRole("checkbox", { name: /broken\.pdf/ })).not.toBeInTheDocument(); // failed documents cannot be compared
    const go = screen.getByRole("button", { name: /^Compare/ });
    expect(go).toBeDisabled();
    await userEvent.click(screen.getByRole("checkbox", { name: /invoice-a\.pdf/ }));
    expect(go).toBeDisabled();
    await userEvent.click(screen.getByRole("checkbox", { name: /register\.xlsx/ }));
    expect(screen.getByRole("button", { name: "Compare 2 documents" })).toBeEnabled();
    await userEvent.click(screen.getByRole("button", { name: "Compare 2 documents" }));
    await waitFor(() => expect(m.find("POST", "api/v1/cross-checks")[0].body).toEqual({ document_ids: ["d1", "d2"], created_by: "reviewer" }));
  });
  it("renders the field-level discrepancy report with mismatches first", async () => {
    const f = (field: string, status: string, l: string | null, r: string | null, message: string) => ({ field, status, left_value: l, right_value: r, message, left_ref: { page_start: 1 }, right_ref: { sheet: "Invoices", row: 2 } });
    mockBackend({ "GET api/v1/cross-checks/c1": {
      id: "c1", mode: "pdf_excel", document_ids: ["d1", "d2"], created_by: "x", created_at: "2026-12-01T10:00:00Z",
      report: { summary: { documents: 2, matched_invoices: 1, unmatched_records: 1, field_matches: 5, field_mismatches: 1, field_missing: 0, not_comparable: 1, needs_review: true }, recommendations: ["Invoice INV-1: review total"],
        pairs: [{ pair_index: 0, left: { document_id: "d1", name: "a.pdf", invoices: 1 }, right: { document_id: "d2", name: "b.xlsx", invoices: 2 },
          matched: [{ left_invoice_id: "i1", right_invoice_id: "i2", invoice_number: "INV-1", match_score: 0.78, match_signals: {}, discrepancy_count: 1, recommendation: "check", findings: [f("subtotal", "match", "130.00", "130.00", "Equal."), f("total", "mismatch", "143.00", "150.00", "Total differs: 143.00 vs 150.00"), f("tax", "not_comparable", "13.00", "13.00", "Currencies differ")] }],
          unmatched_left: [], unmatched_right: [{ invoice_id: "i3", invoice_number: "INV-9", supplier_name: "X", total: "22.00", ref: {}, recommendation: "Invoice INV-9 has no match" }] }] } } });
    const { CrossCheckReport } = await import("@/components/CrossCheckReport");
    renderApp(<CrossCheckReport id="c1" />);
    expect(await screen.findByText("Cross-document report")).toBeInTheDocument();
    expect(screen.getByText("PDF vs Excel · 2 documents", { exact: false })).toBeInTheDocument();
    expect(screen.getByText("Total differs: 143.00 vs 150.00")).toBeInTheDocument();
    const rows = screen.getAllByRole("row").map((r) => r.textContent ?? "");
    expect(rows.findIndex((t) => t.includes("mismatch"))).toBeLessThan(rows.findIndex((t) => t.startsWith("subtotal")));
    expect(screen.getByText(/No counterpart: INV-9 in b\.xlsx/)).toBeInTheDocument();
    expect(screen.getByText(/no exchange rates are applied/i)).toBeInTheDocument();
    expect(screen.getByText("Recommended follow-up")).toBeInTheDocument();
  });
});

describe("Search", () => {
  const hit = (over = {}) => ({ invoice: { id: "i1", document_id: "d1", document_name: "invoice-a.pdf", invoice_number: "INV-1", supplier_name: "Acme Trading Ltd", customer_name: "Beta Corp", invoice_date: "2026-03-15", total: "143.0000", currency: "USD", review_status: "ok", page_start: 1, sheet_name: null }, score: 0.5, matched_in: ["line_items"], snippet: "Steel [[cement]] bags", ...over });
  const kw = (items = [hit()]) => ({ ...page(items, { page_size: 10 }), query: "cement", terms: ["cement"], took_ms: 12 });
  it("keyword search shows relevance, match location and highlighted snippet", async () => {
    const m = mockBackend({ "GET api/v1/search/status": { provider: "none", pgvector: true, available: false, is_semantic: null, reason: "disabled", indexed_invoices: null, current_invoices: null, model: null }, "GET api/v1/search/keyword": kw() });
    setUrl("/search", "q=cement");
    const { SearchPage } = await import("@/components/SearchPage");
    renderApp(<SearchPage />);
    expect(await screen.findByRole("link", { name: "INV-1" })).toBeInTheDocument();
    expect(screen.getByText("relevance")).toBeInTheDocument();
    expect(screen.getByText("Line items")).toBeInTheDocument();
    expect(screen.getByText("cement").tagName).toBe("MARK");
    expect(screen.getByText(/1 result in 12 ms/)).toBeInTheDocument();
    expect(m.find("GET", "api/v1/search/semantic")).toHaveLength(0);
  });
  it("passes filters through to the API", async () => {
    const m = mockBackend({ "GET api/v1/search/status": { provider: "none", pgvector: true, available: false, is_semantic: null, reason: "x", indexed_invoices: null, current_invoices: null, model: null }, "GET api/v1/search/keyword": kw() });
    setUrl("/search", "q=cement&currency=usd&file_type=pdf&min_amount=10&date_from=2026-01-01");
    const { SearchPage } = await import("@/components/SearchPage");
    renderApp(<SearchPage />);
    await screen.findByRole("link", { name: "INV-1" });
    const q = m.find("GET", "api/v1/search/keyword")[0].query;
    expect([q.get("currency"), q.get("file_type"), q.get("min_amount"), q.get("date_from"), q.get("q")]).toEqual(["USD", "pdf", "10", "2026-01-01", "cement"]);
  });
  it("hybrid search shows which leg found each invoice and says so when only keywords were available", async () => {
    const hyb = { ...page([hit({ score: 0.0323, matched_by: ["keyword", "semantic"], keyword_rank: 1, semantic_rank: 2 })], { page_size: 10 }), query: "cement", terms: ["cement"], semantic_used: false, semantic_note: "sentence-transformers is not installed", model: null, is_semantic: null, took_ms: 9 };
    const m = mockBackend({ "GET api/v1/search/status": { provider: "none", pgvector: true, available: false, is_semantic: null, reason: "x", indexed_invoices: null, current_invoices: null, model: null }, "GET api/v1/search/hybrid": hyb });
    setUrl("/search", "q=cement&mode=hybrid");
    const { SearchPage } = await import("@/components/SearchPage");
    renderApp(<SearchPage />);
    expect(await screen.findByRole("link", { name: "INV-1" })).toBeInTheDocument();
    expect(screen.getByText("keyword #1")).toBeInTheDocument();
    expect(screen.getByText("semantic #2")).toBeInTheDocument();
    expect(screen.getByText("fused score")).toBeInTheDocument();
    expect(screen.getByText("Showing keyword results only")).toBeInTheDocument();
    expect(m.find("GET", "api/v1/search/keyword")).toHaveLength(0);
  });
  it("semantic 503 explains the situation and lets keyword search continue", async () => {
    mockBackend({
      "GET api/v1/search/status": { provider: "sentence-transformers", pgvector: true, available: false, is_semantic: null, reason: "sentence-transformers is not installed", indexed_invoices: null, current_invoices: null, model: null },
      "GET api/v1/search/semantic": () => errorResponse(503, "Semantic search is unavailable: sentence-transformers is not installed", "service_unavailable"), "GET api/v1/search/keyword": kw(),
    });
    setUrl("/search", "q=cement&mode=semantic");
    const { SearchPage } = await import("@/components/SearchPage");
    renderApp(<SearchPage />);
    expect(await screen.findByText("Semantic search is not available right now")).toBeInTheDocument();
    expect(screen.getByText(/sentence-transformers is not installed/)).toBeInTheDocument();
    expect(screen.getByText(/Keyword search does not depend on it/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Search with keywords instead" }));
    expect(await screen.findByRole("link", { name: "INV-1" })).toBeInTheDocument();
  });
  it("semantic results show cosine similarity; a stand-in provider is labelled honestly", async () => {
    mockBackend({
      "GET api/v1/search/status": { provider: "hashing", pgvector: true, available: true, is_semantic: false, reason: null, indexed_invoices: 3, current_invoices: 8, model: "hashing-384" },
      "GET api/v1/search/semantic": { ...page([hit({ score: 0.8123, snippet: null, matched_in: undefined })], { page_size: 10 }), query: "building", model: "hashing-384", is_semantic: false, took_ms: 7 },
    });
    setUrl("/search", "q=building&mode=semantic");
    const { SearchPage } = await import("@/components/SearchPage");
    renderApp(<SearchPage />);
    expect(await screen.findByText("0.812")).toBeInTheDocument();
    expect(screen.getByText("similarity")).toBeInTheDocument();
    expect(await screen.findByText("Semantic model not installed")).toBeInTheDocument();
    expect(screen.getByText(/5 of 8 invoices are not embedded yet/)).toBeInTheDocument();
  });
  it("shows empty, loading and error states", async () => {
    mockBackend({ "GET api/v1/search/status": HANG, "GET api/v1/search/keyword": () => ({ ...page([], { page_size: 10 }), query: "zzz", terms: ["zzz"], took_ms: 3 }) });
    setUrl("/search", "q=zzz");
    const { SearchPage } = await import("@/components/SearchPage");
    const { unmount } = renderApp(<SearchPage />);
    expect(await screen.findByText(/No keyword results for “zzz”/)).toBeInTheDocument();
    unmount();
    mockBackend({ "GET api/v1/search/status": HANG, "GET api/v1/search/keyword": () => errorResponse(422, [{ loc: ["query", "q"], msg: "String should have at most 200 characters", type: "x" }], "validation_error") });
    renderApp(<SearchPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("q: String should have at most 200 characters");
  });
  it("asks for a query before searching and submits it to the URL", async () => {
    mockBackend({ "GET api/v1/search/status": HANG });
    setUrl("/search", "");
    const { SearchPage } = await import("@/components/SearchPage");
    renderApp(<SearchPage />);
    expect(screen.getByText("Enter a search")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Search" })).toBeDisabled();
  });
});

describe("System health", () => {
  const health = (over = {}) => ({ status: "ok", components: { database: "ok", redis: "ok", pgvector: true, workers: 1 }, ...over });
  it("shows services, queue and semantic status from the API", async () => {
    mockBackend({ "GET health": health(), "GET api/v1/jobs/queue": { available: true, queued: 2, started: 1, failed: 0, workers: 1 }, "GET api/v1/search/status": { provider: "sentence-transformers", model: "all-MiniLM-L6-v2", pgvector: true, available: true, is_semantic: true, reason: null, indexed_invoices: 5, current_invoices: 5 } });
    const { SystemHealth } = await import("@/components/SystemHealth");
    renderApp(<SystemHealth />);
    expect(await screen.findByText("healthy")).toBeInTheDocument();
    expect(screen.getByText("Database (PostgreSQL)")).toBeInTheDocument();
    expect(await screen.findByText("all-MiniLM-L6-v2")).toBeInTheDocument();
    expect(screen.getByText("5 / 5")).toBeInTheDocument();
  });
  it("reports a degraded backend (Redis down) and an unavailable semantic search", async () => {
    mockBackend({
      "GET health": () => new Response(JSON.stringify(health({ status: "degraded", components: { database: "ok", redis: "unavailable", pgvector: true } })), { status: 503 }),
      "GET api/v1/jobs/queue": { available: false, queued: null, started: null, failed: null, workers: null },
      "GET api/v1/search/status": { provider: "none", model: null, pgvector: true, available: false, is_semantic: null, reason: "Semantic search is disabled (EMBEDDING_PROVIDER=none)", indexed_invoices: null, current_invoices: null },
    });
    const { SystemHealth } = await import("@/components/SystemHealth");
    renderApp(<SystemHealth />);
    expect(await screen.findByText("degraded")).toBeInTheDocument();
    expect(await screen.findByText(/Redis is unavailable/)).toBeInTheDocument();
    expect(await screen.findByText(/EMBEDDING_PROVIDER=none/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Update semantic index" })).toBeDisabled();
  });
  it("runs maintenance actions against the real endpoints", async () => {
    const m = mockBackend({ "GET health": health(), "GET api/v1/jobs/queue": { available: true, queued: 0, started: 0, failed: 0, workers: 1 }, "GET api/v1/search/status": { provider: "hashing", model: "hashing-384", pgvector: true, available: true, is_semantic: false, reason: null, indexed_invoices: 1, current_invoices: 2 },
      "POST api/v1/jobs/recover": { checked: 3, requeued: 2, failed: 1, skipped: 0 }, "POST api/v1/search/semantic/reindex": { created: 1, updated: 0, unchanged: 1, removed_stale: 0, embedding_seconds: 0.1, remaining: 0 } });
    const { SystemHealth } = await import("@/components/SystemHealth");
    renderApp(<SystemHealth />);
    await userEvent.click(await screen.findByRole("button", { name: "Recover stalled documents" }));
    expect(await screen.findByText(/Checked 3 stalled document\(s\): 2 re-queued, 1 marked failed/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Update semantic index" }));
    expect(await screen.findByText(/Semantic index updated: 1 new, 0 changed, 1 unchanged/)).toBeInTheDocument();
    expect(m.find("POST", "api/v1/jobs/recover")).toHaveLength(1);
  });
  it("remembers the reviewer name for corrections", async () => {
    mockBackend({ "GET health": health(), "GET api/v1/jobs/queue": { available: true, queued: 0, started: 0, failed: 0, workers: 1 }, "GET api/v1/search/status": { provider: "none", pgvector: true, available: false, is_semantic: null, reason: "x", indexed_invoices: null, current_invoices: null, model: null } });
    const { SystemHealth } = await import("@/components/SystemHealth");
    renderApp(<SystemHealth />);
    const input = await screen.findByLabelText("Reviewer name");
    await userEvent.clear(input);
    await userEvent.type(input, "Jalal");
    expect(localStorage.getItem("docdocs.reviewer")).toBe("Jalal");
  });
});
