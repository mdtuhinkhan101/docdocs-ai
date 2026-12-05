# Robustness evaluation (success and failure rate on good and bad input)

**SYNTHETIC files** sent to the real API of a running stack (PostgreSQL, Redis, worker, Tesseract). The controls are well-formed; the rest are deliberately broken or hostile. This is not a rate on real-world traffic.

* Controls processed without failure: **10 / 10**
* Bad or edge inputs handled as designed: **12 / 12** (5 refused at upload, 5 failed cleanly with a reason)
* API 5xx errors: 0; documents stuck: 0; unhandled: none
* Wall time for all 22 files (upload + processing): 31.2 s

| File | What it is | Result | Allowed | Reason / message |
|---|---|---|---|---|
| ok_digital_invoice.pdf | control: digital PDF invoice | **processed** ok | processed |  |
| ok_two_invoices.pdf | control: one PDF with two invoices | **needs_review** ok | processed | 2 invoice(s) found, 1 need review |
| ok_register.xlsx | control: Excel register | **needs_review** ok | processed | 2 invoice(s) found, 1 need review |
| ok_table.csv | control: CSV | **needs_review** ok | processed | 3 invoice(s) found, 3 need review |
| ok_legacy.xls | control: legacy .xls, several sheets | **needs_review** ok | processed | 13 invoice(s) found, 6 need review |
| ok_scan_clean.png | control: clean scan, OCR | **processed** ok | processed |  |
| ok_scan_noisy.jpg | control: noisy JPEG scan, OCR | **processed** ok | processed |  |
| ok_multipage.tiff | control: 3-page TIFF, OCR | **processed** ok | processed |  |
| ok_scanned.pdf | control: scanned PDF, low quality | **processed** ok | processed |  |
| ok_upside_down.png | control: upside-down scan | **processed** ok | processed |  |
| bad_garbage.pdf | PDF header followed by random bytes | **failed** ok | failed, rejected | ExtractionError: The PDF is corrupted or cannot be opened |
| bad_password.pdf | password-protected PDF | **failed** ok | failed, rejected | ExtractionError: The PDF is password-protected |
| bad_zero_pages.pdf | PDF with no pages | **failed** ok | failed, rejected | ExtractionError: The PDF has no pages |
| bad_corrupt.png | PNG header + junk | **failed** ok | failed, rejected | ExtractionError: The image is corrupted, unsupported or too large |
| bad_truncated.xlsx | half of a valid workbook | **rejected** ok | failed, rejected | The XLSX file is corrupted (invalid zip container) |
| bad_corrupt.xls | OLE header + zeros | **failed** ok | failed, rejected | ExtractionError: The Excel file is corrupted or cannot be read |
| bad_empty.pdf | zero-byte file | **rejected** ok | rejected | The file is empty |
| bad_disguised.pdf | Windows executable named .pdf | **rejected** ok | rejected | File content does not look like a valid PDF file (wrong or corrupted format) |
| bad_unsupported.txt | unsupported extension | **rejected** ok | rejected | Unsupported file type '.txt'. Allowed: .csv, .jpeg, .jpg, .pdf, .png, .tif, .tiff, .xls, .xlsx |
| bad_zipbomb.xlsx | zip bomb: 299 KB that unpacks to 300 MB | **rejected** ok | rejected | The workbook expands suspiciously much when unzipped (possible decompression bomb) |
| edge_blank_pages.pdf | two blank pages: no text, not an error | **needs_review** ok | needs_review | No text could be extracted from this document; 1 invoice(s) found, 1 need review |
| edge_empty_table.csv | CSV with a header and no rows | **needs_review** ok | needs_review, processed | 0 invoice(s) found, 0 need review; no invoice found |
