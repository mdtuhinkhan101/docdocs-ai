# Milestone 4: invoice segmentation and extraction

## Flow
```
pages (M3) -> segmentation -> provider.extract(segment) -> grounding -> review rules -> PostgreSQL
              (invoices)       rule_based | tabular | mock | llm      (values re-checked      (invoices, line_items,
                                                                      against source text)   original_extraction)
```
Events written per document: `text_extraction`, `segmentation`, `invoice_extraction`, `pipeline`.
Final document status is `completed` only if every invoice passes review; otherwise `needs_review`
(with the reason in `error_message`). Text pages are never lost when the invoice stage fails.

## Segmentation (`app/services/invoices/segmentation.py`)
For every page after the first, evidence for "a new invoice starts here" is summed from: invoice title,
invoice number (same / different / new), "Page x of y" (page 1 / next page / inconsistent), "continued"
markers, supplier (same / different), and whether the previous page had totals. `p = 1/(1+exp(-evidence))`;
decision certainty is `max(p, 1-p)`; below `SEGMENT_MIN_CONFIDENCE` the segment is flagged
(`boundary_uncertain`, reason `uncertain_boundary`). The per-page signals are stored in
`invoices.segmentation_signals`. "Page N of M" that simply counts the pages of a bundle is detected and ignored.
Blank pages attach to the preceding invoice; failed pages attach and flag. **Every page is in exactly one segment.**
Weights are hand-set heuristics, not calibrated probabilities.

Spreadsheets/CSV (`tabular.py`): a header row with an invoice-number column groups rows by invoice number
(one row per line item); rows without a number are kept in a flagged segment; a sheet without such a header is
one flagged segment.

## Providers (`app/services/ai/`)
| Provider | Needs | Confidence meaning |
|---|---|---|
| `rule_based` | nothing | fixed heuristic per rule (labelled 0.9, position 0.7, guess 0.5) |
| `tabular` | header row | 0.95 (cell content) |
| `mock` | tests only | `mock` |
| `anthropic` / `openai` | `LLM_API_KEY`, `LLM_MODEL` env vars | model self-report, **uncalibrated** |

Selection: `LLM_PROVIDER` (default `rule_based`). With a missing key, an HTTP error, a timeout or an unparsable
reply the system falls back to the rule-based extractor and records `provider_fallback` as a review reason.
The key is read only from the environment (`SecretStr`), sent only in a request header, never logged or stored.
The LLM path has been tested only against a mocked HTTP transport; **it has not been run against a real API.**

## Grounding (`grounding.py`)
A provider only proposes values. Each value is re-found in the source lines: strings (case/whitespace/punctuation,
O/0 l/1 S/5 look-alikes, fuzzy for 6+ characters), amounts (any reading of any number: `1.234,50`, `1,234.50`,
OCR-repaired `l234.5O`; whole numbers only, so `234.50` does not ground inside `1234.50`), dates (ISO, `05/03/2026`,
`5 March 2026`), currency (ISO code or symbol). Not found -> value `null`, status `ungrounded`, the rejected proposal is kept in
`original_extraction`. Confidence = provider confidence x match quality x OCR quality.
Line items need all their numbers on one source line; quantity x unit price != amount lowers confidence and flags.

## Review rules (`review.py`)
`ungrounded_value`, `missing_required_field` (`REVIEW_REQUIRED_FIELDS`), `low_confidence` (`REVIEW_MIN_CONFIDENCE`),
`ambiguous_value` (day/month order, 1,234 separators), `totals_inconsistent` (subtotal + tax != total),
`line_item_inconsistent`, `line_item_rejected`, `uncertain_boundary`, `provider_fallback`.

## Persistence
`invoices.original_extraction` is a frozen snapshot (values, raw proposals, sources, notes) so later corrections can
be compared with it. Re-processing marks earlier invoices `is_current=false` (history kept) and inserts new ones.
API (read-only, M6 adds the rest): `GET /api/v1/documents/{id}/invoices[?include_history=true]`, `GET /api/v1/invoices/{id}`.

## Table-aware layout (Milestone 8: `app/services/layout.py`)
Before M8 a line item had to sit on one text line. Now the page readers return words with bounding boxes (digital PDFs: PyMuPDF `get_text("words")`; scans:
Tesseract `image_to_data`), and `build_layout()` turns them into the page text:

1. Words are grouped into visual lines. Ordinary lines stay as read.
2. A **header row** made of known column labels (`ROLE_PHRASES`: description, quantity, unit price, amount, tax rate, discount, unit, code, line no) starts a table. Glued headers
   ("RateQuantity") are split; on scans, header words are fuzzy-matched (rapidfuzz >= 82).
3. Each body row becomes ONE logical line "description | qty | unit price | amount". Numbers are assigned to the column they line up under (left, right or centre aligned).
   A wrapped description (continuation lines above or below the priced row) is merged by the largest vertical gap. A "-" is an empty cell. Serial numbers (1, 2, 3 ...) are dropped from descriptions.
   If a numeric column has no header (scans lose headers), stray numbers that align in a column are inferred as a column.
4. The table ends at a totals row (subtotal, total, tax, gross, payable ...). A table that continues on the next page without a header carries its columns over (`PageLayout.carry`).
5. The layout (line boxes, tables, cells) is stored in `document_pages.layout` (JSONB, migration 0006). Boxes are normalised 0..1. Grounding source references now include `bbox`, and the UI shows where on the page a value came from.

`RuleBasedProvider._table_items` reads the table cells first and falls back to the old line-by-line parser when no table was detected.

### How accurate is it? (all synthetic; read `evaluation/README.md` before quoting a number)
Independent corpus (`evaluation/independent/`, strict scoring: a line item counts only if description, quantity, unit price and amount all match):

| Corpus | Documents | Fields | Line-item precision / recall | Invoices fully exact | Wrong but not flagged |
|---|---|---|---|---|---|
| M7 code, DEV layouts | 104 | 83.0 % | 43.7 / 34.3 | 0.0 % | 78 |
| M8 code, DEV layouts (tuned on these) | 104 | 99.9 % | 94.0 / 93.7 | 85.8 % | 9 |
| M8 code, DEV digital PDFs only | 72 | 100 % | 100 / 100 | 100 % | 0 |
| M8 code, DEV scans only | 32 | 99.6 % | 68.8 / 67.8 | 46.9 % | 9 |
| **HELD-OUT batch 1, first measurement (unseen labels)** | 65 | 77.0 % | 53.7 / 37.2 | 0.0 % | 12 |
| Held-out batch 1 after broadening the vocabulary (now tuned on) | 65 | 98.8 % | 90.4 / 90.4 | 80.0 % | 5 |
| **HELD-OUT batch 2, fresh, first measurement** | 52 | 80.8 % | 63.6 / 46.8 | 0.0 % | 13 |

The honest reading: the engine handles the layouts it was developed against almost perfectly, but **fresh layouts with unfamiliar labels ("Number:", "Challan No:", "Pieces", "Commodity", "Rate/Unit") drop to roughly 80 % field accuracy and about half of the line items.**
Every new label has to be added to the vocabulary, which is cheap but reactive. The LLM provider (not measured, see `evaluation/scripts/run_llm_eval.py`) is the intended fallback for unseen layouts.

## Known limitations
* Synthetic corpora only, generated by the same author as the extractor (independent in code and vocabulary, not in authorship). No real invoices were available.
* Label vocabulary is English plus a few French/German words; Bangla text can be OCR'd (optional `eng+ben`) but is not parsed into fields.
* A table is recognised only if its header uses a known label on the same page; scans with a damaged header fall back to inferred columns (about 47 % of noisy scan invoices come out fully exact).
* A description wrapped above AND below a vertically centred price row can lose its upper part (seen in one held-out layout); rotated digital pages get no layout; a small scan skew is not compensated in the boxes.
* Rule-based confidence is not calibrated. No real-LLM measurement exists.
