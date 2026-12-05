# M5 validation / duplicates / cross-document evaluation (py313, Python 3.13.18)

**All data is synthetic** (generated from `tests/synthetic_invoices.py`). Ground-truth labels were written by the same author as the rules, so these numbers show the implementation matches its own specification on these cases; they are not an estimate of real-world accuracy.

## 1. Validation rules (70 invoices: 33 clean, the rest with one injected fault each)

Exact match of the reported rule-code set: **70/70 (100.0%)**. Mean validation time 0.016 ms/invoice.

| Rule | TP | FP | FN | Precision | Recall |
|---|---|---|---|---|---|
| ARITH_TOTAL | 8 | 0 | 0 | 100.0% | 100.0% |
| ARITH_LINE_SUM | 4 | 0 | 0 | 100.0% | 100.0% |
| ARITH_LINE_ITEM | 2 | 0 | 0 | 100.0% | 100.0% |
| NEGATIVE_AMOUNT | 2 | 0 | 0 | 100.0% | 100.0% |
| MISSING_REQUIRED | 8 | 0 | 0 | 100.0% | 100.0% |
| DATE_FUTURE | 2 | 0 | 0 | 100.0% | 100.0% |
| DATE_INVALID | 2 | 0 | 0 | 100.0% | 100.0% |
| DATE_AMBIGUOUS | 2 | 0 | 0 | 100.0% | 100.0% |
| CURRENCY_MISSING | 2 | 0 | 0 | 100.0% | 100.0% |
| CURRENCY_UNKNOWN | 2 | 0 | 0 | 100.0% | 100.0% |
| AMOUNT_PRECISION | 1 | 0 | 0 | 100.0% | 100.0% |
| LINE_ITEM_INCOMPLETE | 2 | 0 | 0 | 100.0% | 100.0% |

Per injected-fault kind (exact set match):

| Fault | Correct | Total |
|---|---|---|
| ambiguous_date | 2 | 2 |
| bad_currency | 2 | 2 |
| clean | 33 | 33 |
| future_date | 2 | 2 |
| invalid_date | 2 | 2 |
| jpy | 4 | 4 |
| just_over_tolerance | 1 | 1 |
| line_amount | 2 | 2 |
| line_incomplete | 2 | 2 |
| missing_date | 2 | 2 |
| missing_number | 2 | 2 |
| missing_supplier | 2 | 2 |
| missing_total | 2 | 2 |
| negative_total | 2 | 2 |
| no_currency | 2 | 2 |
| subtotal | 2 | 2 |
| tax | 2 | 2 |
| total | 2 | 2 |
| within_tolerance | 2 | 2 |

Failures:

- none

## 2. Duplicate detection (396 labelled pairs: 165 duplicates, 231 non-duplicates)

At the default threshold 0.6: precision **100.0%**, recall **100.0%** (TP 165, FP 0, FN 0).

| Threshold | TP | FP | FN | Precision | Recall |
|---|---|---|---|---|---|
| 0.5 | 165 | 66 | 0 | 71.4% | 100.0% |
| 0.6 | 165 | 0 | 0 | 100.0% | 100.0% |
| 0.7 | 132 | 0 | 33 | 100.0% | 80.0% |
| 0.8 | 99 | 0 | 66 | 100.0% | 60.0% |
| 0.9 | 99 | 0 | 66 | 100.0% | 60.0% |

| Pair kind | Pairs | Flagged as candidate | Expected |
|---|---|---|---|
| exact_copy | 33 | 33 | flagged |
| format_variant | 33 | 33 | flagged |
| no_numbers_different_totals | 33 | 0 | not flagged |
| number_missing_on_both | 33 | 33 | flagged |
| ocr_number_variant | 33 | 33 | flagged |
| same_line_items_everything_else_different | 33 | 0 | not flagged |
| same_number_other_supplier | 33 | 0 | not flagged |
| same_supplier_other_number_total_date | 33 | 0 | not flagged |
| same_supplier_total_date_but_different_number | 33 | 0 | not flagged |
| same_total_and_date_other_supplier_and_number | 33 | 0 | not flagged |
| supplier_missing_on_one_side | 33 | 33 | flagged |
| unrelated_invoices | 33 | 0 | not flagged |

False positives (first 8): none

False negatives (first 8): none

## 3. Cross-document verification (view-level; the DB/API path is covered by the integration tests)

Injected discrepancies detected with the exact expected status: **40/40 (100.0%)**.
Pairs with NO injected discrepancy: 7; of those 0 produced false findings (0 false findings in total across all pairs).
Multi-invoice documents (6 vs 5 invoices shuffled + 1 orphan): all invoices paired to the right counterpart in 10/10; missing and orphan invoice reported correctly in 10/10.

Detected by kind: line_changed 3, tax 6, date 3, line_removed 2, subtotal_total 10, line_added 4, currency 12

Missed: none

## 4. Correction / revalidation / duplicate / cross-check workflow (real PostgreSQL integration tests)

`` (exit code 0)

| Group | Passed | Total |
|---|---|---|
| correction | 10 | 10 |
| revalidation | 5 | 5 |
| duplicates | 5 | 5 |
| cross_check | 4 | 4 |

| Test | Result |
|---|---|
| test_acknowledging_an_issue_updates_status_and_survives_revalidation | PASSED |
| test_ambiguous_date_is_a_warning | PASSED |
| test_arithmetic_error_is_reported_with_sources_and_sets_review_status | PASSED |
| test_clean_invoice_validates_with_no_issues_and_one_history_run | PASSED |
| test_clearing_a_required_field_creates_a_missing_issue | PASSED |
| test_correcting_a_number_removes_a_stale_candidate_suggestion | PASSED |
| test_correction_chain_keeps_every_step | PASSED |
| test_correction_history_is_immutable | PASSED |
| test_correction_that_breaks_arithmetic_flips_status_back_to_needs_review | PASSED |
| test_correction_updates_value_keeps_original_and_records_history | PASSED |
| test_correction_validation_errors_apply_nothing | PASSED |
| test_currency_mismatch_between_documents_is_not_treated_as_equal | PASSED |
| test_duplicate_candidate_found_explained_and_resolved_without_deleting_anything | PASSED |
| test_future_date_warns_but_does_not_reject_or_block_completion | PASSED |
| test_identical_line_items_on_different_invoices_are_not_duplicates | PASSED |
| test_invalid_date_text_becomes_date_invalid | PASSED |
| test_line_sum_and_line_item_errors | PASSED |
| test_missing_required_field_issue | PASSED |
| test_multi_field_and_line_item_correction_in_one_request | PASSED |
| test_new_endpoints_require_the_api_key | PASSED |
| test_pdf_to_excel_verification_with_missing_and_mismatching_records | PASSED |
| test_pdf_to_pdf_verification_reports_field_discrepancies | PASSED |
| test_reason_required_noop_duplicate_and_empty_requests | PASSED |
| test_repeated_identical_lines_inside_one_invoice_are_fine | PASSED |
| test_reprocess_requires_explicit_confirmation_when_corrections_exist | PASSED |
| test_rerun_validation_adds_history_and_old_runs_stay_unchanged | PASSED |
| test_same_number_different_supplier_is_not_flagged | PASSED |
| test_three_documents_and_selection_rules | PASSED |
| test_user_can_come_from_header_when_not_in_body | PASSED |
| test_validation_endpoints_404 | PASSED |
