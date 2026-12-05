# M4 invoice extraction evaluation (py311, Python 3.11.18)

Corpus: 23 synthetic documents, 37 invoices (3 layouts, US/EU number formats, USD/EUR/GBP). Synthetic text, not real invoices. Mock rows test the pipeline and say nothing about real LLM quality.

| Run | Seg. docs exact | Seg. invoice recall | Field accuracy | Invoice exact match | Line-item P / R | Flagged for review | Wrong but NOT flagged | ms/doc |
|---|---|---|---|---|---|---|---|---|
| rule_based / clean text | 100.0% | 100.0% | 100.0% (296/296) | 100.0% | 1.00 / 1.00 | 3 | 0 | 3.14 |
| rule_based / OCR-like noise 2% of look-alike characters | 100.0% | 100.0% | 96.3% (285/296) | 64.9% | 0.98 / 0.97 | 9 | 6 | 3.12 |
| rule_based / OCR-like noise 5% of look-alike characters | 100.0% | 100.0% | 95.3% (282/296) | 56.8% | 0.93 / 0.92 | 11 | 7 | 3.51 |
| rule_based / OCR-like noise 10% of look-alike characters | 100.0% | 100.0% | 92.9% (275/296) | 40.5% | 0.91 / 0.90 | 15 | 9 | 3.22 |
| mock oracle (returns ground truth; tests grounding only) | 100.0% | 100.0% | 100.0% (296/296) | 100.0% | 1.00 / 1.00 | 3 | 0 | 4.86 |
| mock hallucinating (3 wrong fields per invoice; tests grounding rejection) | 100.0% | 100.0% | 63.5% (188/296) | 0.0% | 1.00 / 1.00 | 37 | 0 | 4.24 |
| mock failing -> rule_based fallback | 100.0% | 100.0% | 100.0% (296/296) | 100.0% | 1.00 / 1.00 | 37 | 0 | 3.13 |

## Per-field accuracy (rule_based / clean text)

| Field | Correct | Total | Accuracy |
|---|---|---|---|
| invoice_number | 37 | 37 | 100.0% |
| invoice_date | 37 | 37 | 100.0% |
| supplier_name | 37 | 37 | 100.0% |
| customer_name | 37 | 37 | 100.0% |
| subtotal | 37 | 37 | 100.0% |
| tax | 37 | 37 | 100.0% |
| total | 37 | 37 | 100.0% |
| currency | 37 | 37 | 100.0% |

## Per-field accuracy (rule_based / 5% OCR-like noise)

| Field | Correct | Total | Accuracy |
|---|---|---|---|
| invoice_number | 32 | 37 | 86.5% |
| invoice_date | 36 | 37 | 97.3% |
| supplier_name | 37 | 37 | 100.0% |
| customer_name | 34 | 37 | 91.9% |
| subtotal | 36 | 37 | 97.3% |
| tax | 37 | 37 | 100.0% |
| total | 33 | 37 | 89.2% |
| currency | 37 | 37 | 100.0% |

## Scale

300-invoice bundle (300 pages): segmentation 0.021 s, extraction 0.601 s, 300 segments, every invoice start found: True.
