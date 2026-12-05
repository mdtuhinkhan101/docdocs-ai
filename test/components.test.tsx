import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Pagination, StatusBadge, ErrorState } from "@/components/ui";
import { Sidebar } from "@/components/Sidebar";

import { HANG, doc, errorResponse, invoice, mockBackend, page, renderApp, setUrl } from "./helpers";

vi.mock("next/navigation", async () => (await import("./helpers")).navigationMock);
beforeEach(() => setUrl("/", ""));
afterEach(() => vi.unstubAllGlobals());

describe("ui primitives", () => {
  it("StatusBadge renders a readable label", () => { renderApp(<StatusBadge status="needs_review" />); expect(screen.getByText("needs review")).toBeInTheDocument(); });
  it("Pagination shows the range and disables the edges", async () => {
    const onPage = vi.fn();
    renderApp(<Pagination page={1} pages={3} total={40} pageSize={15} onPage={onPage} />);
    expect(screen.getByText("1–15 of 40")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous page" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(onPage).toHaveBeenCalledWith(2);
  });
  it("ErrorState shows the message, request id and a working retry", async () => {
    const retry = vi.fn();
    const { ApiError } = await import("@/lib/api");
    renderApp(<ErrorState error={new ApiError(500, "boom", "Server exploded", "req-9")} onRetry={retry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Server exploded");
    expect(screen.getByText(/req-9/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /retry/i }));
    expect(retry).toHaveBeenCalled();
  });
  it("Sidebar marks the current page", () => {
    setUrl("/documents/abc", "");
    renderApp(<Sidebar />);
    const links = screen.getAllByRole("link", { name: "Documents" });
    expect(links[0]).toHaveAttribute("aria-current", "page");
    expect(screen.getAllByRole("link", { name: "Dashboard" })[0]).not.toHaveAttribute("aria-current");
  });
});

describe("Dashboard", () => {
  const dash = (over = {}) => ({
    documents: { total: 9, by_status: { completed: 4, needs_review: 2, failed: 3 }, by_type: { pdf: 7, xlsx: 1, csv: 1 }, uploaded_last_24h: 9, failed: 3 },
    invoices: { total_current: 8, by_review_status: { ok: 6, needs_review: 2 } }, validation: { open_issues_by_severity: { error: 3, warning: 6 }, top_open_rules: [{ rule_code: "ARITH_TOTAL", count: 2 }] },
    duplicates: { by_status: { candidate: 6 }, candidates_awaiting_review: 6 }, corrections: { total: 1, invoices_corrected: 1 }, processing: { average_pipeline_seconds: 0.14 },
    totals_by_currency: [{ currency: "USD", invoices: 7, total_amount: "1052.00" }], queue: { available: true, queued: 0, started: 0, failed: 0, workers: 1 },
    search: { semantic_available: false, semantic_is_semantic: null, indexed_invoices: null, reason: "x" }, ...over,
  });
  it("shows the numbers returned by the API (and nothing else)", async () => {
    mockBackend({ "GET api/v1/dashboard": dash(), "GET api/v1/documents": page([doc({ original_name: "recent.pdf" })]) });
    const { default: Dashboard } = await import("@/app/page");
    renderApp(<Dashboard />);
    await screen.findByText("Total documents");
    const stat = (label: string) => screen.getByRole("link", { name: new RegExp(`^${label}`) });
    expect(stat("Total documents")).toHaveTextContent("9");
    expect(stat("Processed")).toHaveTextContent("6");
    expect(stat("Failed")).toHaveTextContent("3");
    expect(stat("Extracted invoices")).toHaveTextContent("8");
    expect(stat("Need review")).toHaveTextContent("2");
    expect(stat("Duplicate candidates")).toHaveTextContent("6");
    expect(await screen.findByText("recent.pdf")).toBeInTheDocument();
    expect(screen.getByText(/never converted/i)).toBeInTheDocument();
  });
  it("shows an error with retry when the API fails", async () => {
    mockBackend({ "GET api/v1/dashboard": () => errorResponse(500, "Internal server error", "internal_error"), "GET api/v1/documents": page([]) });
    const { default: Dashboard } = await import("@/app/page");
    renderApp(<Dashboard />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Internal server error");
    expect(screen.getByRole("button", { name: /retry/i })).toBeInTheDocument();
  });
  it("shows an empty state when there are no documents", async () => {
    mockBackend({ "GET api/v1/dashboard": dash({ documents: { total: 0, by_status: {}, by_type: {}, uploaded_last_24h: 0, failed: 0 }, invoices: { total_current: 0, by_review_status: {} }, totals_by_currency: [], validation: { open_issues_by_severity: {}, top_open_rules: [] } }), "GET api/v1/documents": page([]) });
    const { default: Dashboard } = await import("@/app/page");
    renderApp(<Dashboard />);
    expect((await screen.findAllByText("No documents yet")).length).toBeGreaterThan(0);
    expect(screen.getByText("No activity yet")).toBeInTheDocument();
  });
  it("shows loading skeletons first", async () => {
    mockBackend({ "GET api/v1/dashboard": HANG, "GET api/v1/documents": HANG });
    const { default: Dashboard } = await import("@/app/page");
    renderApp(<Dashboard />);
    expect(screen.getByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(screen.queryByText("Total documents")).not.toBeInTheDocument();
  });
});

describe("Upload", () => {
  class FakeXHR {
    static last: FakeXHR; upload: { onprogress?: (e: unknown) => void } = {}; onload?: () => void; onerror?: () => void; onabort?: () => void; status = 202; responseText = ""; sent?: FormData; url = "";
    open(_m: string, url: string) { this.url = url; FakeXHR.last = this; }
    send(body: FormData) { this.sent = body; }
    abort() { this.onabort?.(); }
  }
  beforeEach(() => vi.stubGlobal("XMLHttpRequest", FakeXHR));
  const file = (name: string, size = 100, type = "application/pdf") => { const f = new File(["x"], name, { type }); Object.defineProperty(f, "size", { value: size }); return f; };

  it("refuses unsupported/empty/oversized files with feedback and does not upload them", async () => {
    mockBackend({});
    const { UploadPanel } = await import("@/components/UploadPanel");
    renderApp(<UploadPanel />);
    const input = screen.getByTestId("file-input");
    await userEvent.upload(input, [file("notes.txt", 10, "text/plain"), file("big.pdf", 101 * 1024 * 1024), file("ok.pdf")], { applyAccept: false });
    expect(screen.getByText(/Unsupported file type ".txt"/)).toBeInTheDocument();
    expect(screen.getByText(/larger than 100 MB/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Upload 1 file" })).toBeEnabled();
    expect(screen.getByText(/1 ready · 2 cannot be uploaded/)).toBeInTheDocument();
  });
  it("accepts drag and drop of several files", async () => {
    mockBackend({});
    const { UploadPanel } = await import("@/components/UploadPanel");
    renderApp(<UploadPanel />);
    fireEvent.drop(screen.getByTestId("dropzone"), { dataTransfer: { files: [file("a.pdf"), file("b.xlsx", 5, "application/vnd.ms-excel"), file("c.csv", 5, "text/csv")] } });
    expect(await screen.findByRole("button", { name: "Upload 3 files" })).toBeEnabled();
  });
  it("blocks more than 20 files", async () => {
    mockBackend({});
    const { UploadPanel } = await import("@/components/UploadPanel");
    renderApp(<UploadPanel />);
    await userEvent.upload(screen.getByTestId("file-input"), Array.from({ length: 21 }, (_, i) => file(`f${i}.pdf`, 10 + i)));
    expect(screen.getByText(/at most 20 files/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Upload 21 files/ })).toBeDisabled();
  });
  it("uploads with progress, then tracks real processing status and links to the document", async () => {
    mockBackend({ "GET api/v1/documents/d1/status": { id: "d1", status: "processing", stage: "text_extraction", pages_done: 1, page_count: 2, progress_percent: 50, overall_progress_percent: 36, attempts: 1, max_attempts: 3, error_message: null, updated_at: "" } });
    const { UploadPanel } = await import("@/components/UploadPanel");
    renderApp(<UploadPanel />);
    await userEvent.upload(screen.getByTestId("file-input"), file("inv.pdf"));
    await userEvent.click(screen.getByRole("button", { name: "Upload 1 file" }));
    expect(FakeXHR.last.url).toBe("/api/proxy/api/v1/documents");
    expect(FakeXHR.last.sent!.getAll("files")).toHaveLength(1);
    act(() => FakeXHR.last.upload.onprogress?.({ lengthComputable: true, loaded: 50, total: 100 }));
    expect(screen.getByRole("progressbar", { name: "Upload progress" })).toHaveAttribute("aria-valuenow", "50");
    FakeXHR.last.responseText = JSON.stringify({ accepted: 1, duplicates: 0, rejected: 0, results: [{ filename: "inv.pdf", status: "accepted", document_id: "d1", queued: true }] });
    act(() => FakeXHR.last.onload?.());
    expect(await screen.findByText("Upload result")).toBeInTheDocument();
    expect(await screen.findByRole("progressbar", { name: "Progress of inv.pdf" })).toHaveAttribute("aria-valuenow", "36");
    expect(screen.getByText("text extraction")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Details" })).toHaveAttribute("href", "/documents/d1");
  });
  it("reports duplicates and server-side rejections per file", async () => {
    mockBackend({});
    const { UploadPanel } = await import("@/components/UploadPanel");
    renderApp(<UploadPanel />);
    await userEvent.upload(screen.getByTestId("file-input"), [file("dup.pdf"), file("bad.pdf", 20)]);
    await userEvent.click(screen.getByRole("button", { name: "Upload 2 files" }));
    FakeXHR.last.responseText = JSON.stringify({ accepted: 0, duplicates: 1, rejected: 1, results: [{ filename: "dup.pdf", status: "duplicate", document_id: "d9" }, { filename: "bad.pdf", status: "rejected", error: "File content does not match .pdf" }] });
    act(() => FakeXHR.last.onload?.());
    expect(await screen.findByText("Identical file already uploaded")).toBeInTheDocument();
    expect(screen.getByText("File content does not match .pdf")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open existing" })).toHaveAttribute("href", "/documents/d9");
  });
  it("shows the server error when the whole upload fails", async () => {
    mockBackend({});
    const { UploadPanel } = await import("@/components/UploadPanel");
    renderApp(<UploadPanel />);
    await userEvent.upload(screen.getByTestId("file-input"), file("a.pdf"));
    await userEvent.click(screen.getByRole("button", { name: "Upload 1 file" }));
    FakeXHR.last.status = 413; FakeXHR.last.responseText = JSON.stringify({ detail: "Request body too large", code: "payload_too_large" });
    act(() => FakeXHR.last.onload?.());
    expect(await screen.findByText("Request body too large")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Upload 1 file" })).toBeEnabled(); // can try again
  });
  it("offers retry for a failed document and calls the reprocess endpoint", async () => {
    const m = mockBackend({
      "GET api/v1/documents/d1/status": { id: "d1", status: "failed", stage: "failed", pages_done: 0, page_count: null, progress_percent: null, overall_progress_percent: 0, attempts: 3, max_attempts: 3, error_message: "The PDF has no pages", updated_at: "" },
      "POST api/v1/documents/d1/reprocess": { document_id: "d1", status: "queued", queued: true },
    });
    const { TrackedDocument } = await import("@/components/UploadPanel");
    renderApp(<TrackedDocument id="d1" name="broken.pdf" />);
    expect(await screen.findByText("The PDF has no pages")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Retry/ }));
    const dialog = screen.getByRole("dialog");
    await userEvent.click(within(dialog).getByRole("button", { name: "Reprocess" }));
    await waitFor(() => expect(m.find("POST", "api/v1/documents/d1/reprocess")).toHaveLength(1));
    expect(m.find("POST", "api/v1/documents/d1/reprocess")[0].query.get("full")).toBe("false");
  });
});

describe("Documents list", () => {
  const rows = [doc(), doc({ id: "d2", original_name: "broken.pdf", status: "failed", error_message: "The PDF has no pages", page_count: null, pages_done: 0 })];
  it("shows loading, then rows with status, progress and error information", async () => {
    mockBackend({ "GET api/v1/documents": page(rows) });
    const { DocumentsList } = await import("@/components/DocumentsList");
    renderApp(<DocumentsList />);
    expect(await screen.findByText("invoice-a.pdf")).toBeInTheDocument();
    expect(screen.getByText("The PDF has no pages")).toBeInTheDocument();
    expect(screen.getAllByRole("progressbar")).toHaveLength(2);
    expect(screen.getByRole("link", { name: "invoice-a.pdf" })).toHaveAttribute("href", "/documents/d1");
    expect(screen.getByRole("button", { name: /Retry$/ })).toBeInTheDocument(); // failed rows offer Retry
  });
  it("passes filters, search and page to the API", async () => {
    const m = mockBackend({ "GET api/v1/documents": page(rows, { total: 40, pages: 3 }) });
    const { DocumentsList } = await import("@/components/DocumentsList");
    renderApp(<DocumentsList />);
    await screen.findByText("invoice-a.pdf");
    await userEvent.selectOptions(screen.getByLabelText("Status"), "failed");
    await waitFor(() => expect(m.calls.at(-1)!.query.get("status")).toBe("failed"));
    await userEvent.selectOptions(screen.getByLabelText("File type"), "pdf");
    await waitFor(() => expect(m.calls.at(-1)!.query.get("file_type")).toBe("pdf"));
    await userEvent.type(screen.getByLabelText("Search by file name"), "acme");
    await waitFor(() => expect(m.calls.at(-1)!.query.get("q")).toBe("acme"), { timeout: 2000 });
    await userEvent.click(await screen.findByRole("button", { name: "Next page" }));
    await waitFor(() => expect(m.calls.at(-1)!.query.get("page")).toBe("2"));
    expect(m.calls.at(-1)!.query.get("status")).toBe("failed");
  });
  it("shows an empty state, distinguishing no data from no matches", async () => {
    mockBackend({ "GET api/v1/documents": page([]) });
    const { DocumentsList } = await import("@/components/DocumentsList");
    const { unmount } = renderApp(<DocumentsList />);
    expect(await screen.findByText("No documents yet")).toBeInTheDocument();
    unmount(); setUrl("/documents", "status=failed");
    renderApp(<DocumentsList />);
    expect(await screen.findByText("No documents match these filters")).toBeInTheDocument();
  });
  it("shows an error state with retry", async () => {
    let fail = true;
    const m = mockBackend({ "GET api/v1/documents": () => (fail ? errorResponse(502, "The backend API is not reachable from the frontend server.", "backend_unreachable") : page(rows)) });
    const { DocumentsList } = await import("@/components/DocumentsList");
    renderApp(<DocumentsList />);
    expect(await screen.findByRole("alert")).toHaveTextContent("not reachable");
    fail = false;
    await userEvent.click(screen.getByRole("button", { name: /^Retry$/ }));
    expect(await screen.findByText("invoice-a.pdf")).toBeInTheDocument();
    expect(m.calls.length).toBeGreaterThan(1);
  });
  it("re-queues all failed documents and reports the outcome", async () => {
    const m = mockBackend({ "GET api/v1/documents": page(rows), "POST api/v1/documents/reprocess-failed": { requested: 2, queued: 1, skipped_with_corrections: 1, document_ids: ["d2"] } });
    const { DocumentsList } = await import("@/components/DocumentsList");
    renderApp(<DocumentsList />);
    await screen.findByText("invoice-a.pdf");
    await userEvent.click(screen.getByRole("button", { name: /Retry all failed/ }));
    expect(await screen.findByText(/1 of 2 queued; 1 skipped because they have manual corrections/)).toBeInTheDocument();
    expect(m.find("POST", "api/v1/documents/reprocess-failed")).toHaveLength(1);
  });
  it("explains a 409 on reprocess (corrections would be lost)", async () => {
    mockBackend({ "GET api/v1/documents": page([rows[1]]), "POST api/v1/documents/d2/reprocess": () => errorResponse(409, "Invoices of this document have manual corrections; pass discard_corrections=true to confirm.", "conflict") });
    const { DocumentsList } = await import("@/components/DocumentsList");
    renderApp(<DocumentsList />);
    await userEvent.click(await screen.findByRole("button", { name: /Retry$/ }));
    await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Reprocess" }));
    expect(await screen.findByText(/pass discard_corrections=true/)).toBeInTheDocument();
  });
});

describe("Document detail", () => {
  it("shows filename, processing history, page text and extracted invoices with source pages", async () => {
    mockBackend({
      "GET api/v1/documents/d1": { ...doc(), events: [{ stage: "text_extraction", status: "ok", message: "2 pages", duration_ms: 120, created_at: "2026-12-01T10:00:05Z" }, { stage: "invoice_extraction", status: "failed", message: "provider error", duration_ms: 5, created_at: "2026-12-01T10:00:09Z" }] },
      "GET api/v1/documents/d1/status": { id: "d1", status: "completed", stage: "done", pages_done: 2, page_count: 2, progress_percent: 100, overall_progress_percent: 100, attempts: 1, max_attempts: 3, queue_state: null, error_message: null, updated_at: "" },
      "GET api/v1/documents/d1/invoices": page([invoice()]),
      "GET api/v1/documents/d1/pages": page([{ page_number: 1, sheet_name: null, method: "text_layer", status: "ok", ocr_confidence: null, duration_ms: 4, error: null, characters: 20, content: "INVOICE INV-1\nTotal: 143.00" }]),
    });
    const { DocumentDetail } = await import("@/components/DocumentDetail");
    renderApp(<DocumentDetail id="d1" />);
    expect(await screen.findByRole("heading", { name: "invoice-a.pdf" })).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "INV-1" })).toHaveAttribute("href", "/invoices/i1");
    expect(screen.getByText("page 1")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Pages" }));
    expect(await screen.findByText(/Total: 143\.00/)).toBeInTheDocument();
    expect(screen.getByText("Page 1")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "History" }));
    expect(await screen.findByText("2 pages")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Errors" }));
    expect(await screen.findByText("provider error")).toBeInTheDocument();
  });
  it("shows a not-found error for an unknown document", async () => {
    mockBackend({ "GET api/v1/documents/nope": () => errorResponse(404, "Document not found", "not_found"), "GET api/v1/documents/nope/status": () => errorResponse(404, "Document not found", "not_found") });
    const { DocumentDetail } = await import("@/components/DocumentDetail");
    renderApp(<DocumentDetail id="nope" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Document not found");
  });
});
