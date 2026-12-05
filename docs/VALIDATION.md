# Milestone 5: validation, duplicates, cross-document verification, corrections

## Flow
```
extraction (M4) -> detect duplicates -> validate (trigger "extraction") -> review_status / document status
person action   -> correction | issue acknowledgement | duplicate decision -> (re)detect + revalidate -> statuses
```
Events per document now: `text_extraction, segmentation, invoice_extraction, validation, pipeline`
(+ `correction` when a person edits). A failure in the validation step never loses extracted invoices.

## Validation rules (`app/services/validation/rules.py`, pure Decimal logic)
| Code | Severity | Meaning |
|---|---|---|
| ARITH_TOTAL | error | subtotal + tax != total (missing tax counts as 0 and the message says so) |
| ARITH_LINE_SUM | error / warning | sum of line amounts != subtotal (warning when some amounts are missing, nothing is guessed) |
| ARITH_LINE_ITEM | error | quantity x unit price != amount |
| NEGATIVE_AMOUNT / NEGATIVE_QUANTITY | warning | credit notes are legitimate |
| AMOUNT_PRECISION | warning | more decimals than the currency has (JPY 0, KWD 3, else 2) |
| LINE_ITEM_INCOMPLETE | warning | a line item lacks quantity, price or amount |
| CURRENCY_MISSING / CURRENCY_UNKNOWN | warning | amounts without a currency / not an ISO 4217 code |
| MISSING_REQUIRED | error | a field from `REVIEW_REQUIRED_FIELDS` is empty |
| FIELD_UNSUPPORTED | error/warning | extraction proposed a value that grounding could not find in the source |
| DATE_INVALID | error | the date text is not a real date (31/02/2026) |
| DATE_AMBIGUOUS | warning | day/month could be swapped; cleared once a person corrects the date |
| DATE_FUTURE | **warning only** | after today + `VALIDATION_FUTURE_DATE_GRACE_DAYS`; proforma invoices can be legitimate; switch off with `VALIDATION_FUTURE_DATE_WARNING=false` |
| DUPLICATE_CANDIDATE / DUPLICATE_CONFIRMED | warning / error | from the duplicate table (below) |

Tolerance: `VALIDATION_AMOUNT_TOLERANCE` (default 0.01) is the allowed difference for a 2-decimal currency and is scaled to the
currency's smallest unit (JPY x100, KWD /10). Money never touches `float`.
Every issue stores: rule code, severity, field, message, actual, expected, source references, resolution status
(`open` / `acknowledged` by a person / `resolved` automatically when a later run no longer reports it).
Each run is a row in `validation_runs`; old runs are history and are never rewritten (only an issue's resolution status can change).
An acknowledgement is carried to the next run only if the finding is identical (same rule, field, actual and expected values).

Review status: any open error -> `needs_review`; otherwise `corrected` if a person edited the invoice; otherwise `needs_review` while an
extraction-time reason that validation does not cover remains (uncertain boundary, ambiguous value); otherwise `ok`.
Document status follows its invoices (`completed` only when every invoice is `ok`/`corrected`).

## Duplicate detection (`duplicates.py`)
Pair score = weighted sum (all weights and the threshold are settings): number 0.40, supplier 0.25, total 0.20, date 0.10, line items 0.05;
candidates need `DUPLICATE_MIN_SCORE` (0.6). Every pair stores its signals and a text explanation. Guard rails: different known
invoice numbers, different known suppliers, or no number-or-total match cap the score below the threshold; identical line items can never
create a candidate on their own (they appear on many legitimate invoices). A candidate is a suggestion; `PATCH /duplicates/{id}` records
`confirmed` or `dismissed` (who, when, why). Nothing is ever deleted, merged or overwritten, and re-detection never touches a human decision.
Blocking uses indexed normalised invoice number and total, so a pair with neither in common is not even scored.

## Cross-document verification (`crosscheck.py`)
2 to `CROSSCHECK_MAX_DOCUMENTS` documents (PDF/image/Excel/CSV in any mix); every document pair is compared. Invoices are matched one-to-one with the
same scorer (threshold `CROSSCHECK_MATCH_THRESHOLD`), then invoice date, subtotal, tax, total, currency and line items are compared
(statuses `match`, `mismatch`, `missing`, `not_comparable`). **Different currencies are never compared**: the currency mismatch is reported and the amounts are
`not_comparable` (no exchange-rate source exists). Unmatched invoices are reported as missing on the other side. Each finding keeps both document references
(document id/name, invoice id, page or sheet+row, supporting text). The whole report is stored in `cross_checks.summary` and as rows in `cross_check_findings`.
It compares the CURRENT values, i.e. including manual corrections.

## Manual corrections (`POST /invoices/{id}/corrections`)
Editable: the 8 header fields and `line_items[N].description|quantity|unit_price|amount`. One request is one transaction (all or nothing). Values are
parsed strictly (ISO dates, plain decimals, 3-letter currency). A reason is required (`CORRECTION_REQUIRE_REASON`); the user comes from `corrected_by` or the `X-User` header.
Each edit appends a row (original AI value, previous value, new value, user, reason, timestamp) to `manual_corrections`, which is append-only: the API has no
update/delete route and PostgreSQL triggers reject UPDATE, DELETE and TRUNCATE (reset only with `SET LOCAL app.allow_history_reset = 'on'`, used by the test fixture); an invoice that has
corrections cannot be deleted. `invoices.original_extraction` is never modified. After the edit duplicates are re-detected, validation re-runs (trigger `correction`)
and review/document status are updated. Re-processing a document with corrected invoices returns 409 unless `discard_corrections=true`.

## Endpoints (all under /api/v1, X-API-Key required)
`GET /invoices/{id}/validation`, `GET /invoices/{id}/validation/history`, `POST /invoices/{id}/validation`, `PATCH /validation-issues/{id}`,
`GET /duplicates`, `GET /invoices/{id}/duplicates`, `POST /invoices/{id}/duplicates/detect`, `PATCH /duplicates/{id}`,
`POST /cross-checks`, `GET /cross-checks`, `GET /cross-checks/{id}`, `POST /invoices/{id}/corrections`, `GET /invoices/{id}/corrections`.

## Limitations
- Evaluated only on synthetic data whose labels were written together with the rules (see `evaluation/reports/m5_*`).
- Duplicate blocking uses the normalised invoice number and the total: a pair whose number is OCR-garbled AND whose total differs or is missing is not scored.
- Corrections cannot add or remove line items, and there is no undo (a revert is a new correction).
- No user accounts: `corrected_by` is a free-text value or the `X-User` header supplied by the caller; it is not authenticated.
- No currency conversion; cross-currency amounts are reported as not comparable.
- Cross-document verification compares every pair of selected documents; with many documents the report is large.
- Tax-rate plausibility, due dates, purchase-order matching and supplier master data are not validated.
- A person can still acknowledge an error; the system records who and why but cannot judge whether that was right.
