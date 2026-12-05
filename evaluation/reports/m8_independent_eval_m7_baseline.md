# Independent evaluation: m7_baseline

Provider `rule_based`, Python 3.13.18, 104 documents, 46.2 s total, peak RSS 483.3 MB.

**SYNTHETIC documents written by the same author as the extractor; independent in code/vocabulary, not authorship.** Scores are strict: all fields of a line item must match; a null label requires a null prediction.

| Group | Docs | Success | Seg. recall | Field acc. | Invented | Line-item P / R | Invoices exact | Flagged | Errors unflagged | s/page |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 104 | 100.0% | 100.0% | 83.0% | 0 | 43.7% / 34.3% | 0.0% | 42 | 78 | 0.361 |
| cond:digital | 72 | 100.0% | 100.0% | 84.5% | 0 | 43.2% / 36.5% | 0.0% | 25 | 63 | 0.018 |
| cond:scan | 32 | 100.0% | 100.0% | 78.9% | 0 | 46.8% / 25.2% | 0.0% | 17 | 15 | 1.388 |
| cond:scan_clean | 8 | 100.0% | 100.0% | 75.0% | 0 | 54.5% / 18.2% | 0.0% | 5 | 3 | 0.526 |
| cond:scan_combined | 8 | 100.0% | 100.0% | 78.1% | 0 | 57.1% / 20.5% | 0.0% | 6 | 2 | 2.534 |
| cond:scan_noise | 8 | 100.0% | 100.0% | 79.7% | 0 | 45.0% / 29.0% | 0.0% | 3 | 5 | 1.914 |
| cond:scan_rotate | 8 | 100.0% | 100.0% | 82.8% | 0 | 40.6% / 32.5% | 0.0% | 3 | 5 | 0.576 |
| kind:34 line items | 8 | 100.0% | 100.0% | 84.4% | 0 | 43.2% / 37.1% | 0.0% | 3 | 5 | 0.035 |
| kind:credit | 8 | 100.0% | 100.0% | 84.4% | 0 | 36.4% / 33.3% | 0.0% | 1 | 7 | 0.016 |
| kind:missing | 24 | 100.0% | 100.0% | 84.9% | 0 | 43.8% / 36.5% | 0.0% | 12 | 12 | 0.017 |
| kind:single invoice | 56 | 100.0% | 100.0% | 81.2% | 0 | 47.6% / 30.7% | 0.0% | 21 | 35 | 0.801 |
| kind:three invoices | 8 | 100.0% | 100.0% | 84.4% | 0 | 38.4% / 33.7% | 0.0% | 5 | 19 | 0.009 |
| style:bd_vat | 13 | 100.0% | 100.0% | 75.0% | 0 | 93.0% / 88.9% | 0.0% | 6 | 9 | 0.366 |
| style:classic | 13 | 100.0% | 100.0% | 88.3% | 0 | 92.0% / 88.0% | 0.0% | 6 | 9 | 0.345 |
| style:euro | 13 | 100.0% | 100.0% | 85.8% | 0 | 35.2% / 28.1% | 0.0% | 2 | 13 | 0.326 |
| style:extra_cols | 13 | 100.0% | 100.0% | 89.2% | 0 | 0.0% / 0.0% | 0.0% | 1 | 14 | 0.363 |
| style:item_rate | 13 | 100.0% | 100.0% | 82.5% | 0 | 0.0% / 0.0% | 0.0% | 5 | 10 | 0.355 |
| style:two_col | 13 | 100.0% | 100.0% | 74.2% | 0 | 28.8% / 24.1% | 0.0% | 14 | 1 | 0.368 |
| style:wrapped_middle | 13 | 100.0% | 100.0% | 85.8% | 0 | 35.1% / 21.5% | 0.0% | 4 | 11 | 0.407 |
| style:wrapped_top | 13 | 100.0% | 100.0% | 83.3% | 0 | 35.8% / 25.0% | 0.0% | 4 | 11 | 0.356 |

## Per-field accuracy (ALL)

| Field | Accuracy |
|---|---|
| invoice_number | 89.2% |
| invoice_date | 100.0% |
| supplier_name | 15.0% |
| customer_name | 100.0% |
| subtotal | 91.7% |
| tax | 91.7% |
| total | 89.2% |
| currency | 87.5% |

## First error examples

* `classic_single_0.pdf` supplier_name: predicted 'Summit Office Systems Inc                  INVOICE', expected 'Summit Office Systems Inc'
* `classic_single_0.pdf` line_items: not found ["('steel shelving unit model 792', Decimal('25'), Decimal('596'), Decimal('14900.00'))"]; extra []
* `classic_single_1.pdf` supplier_name: predicted 'Delta River Logistics Ltd                   INVOICE', expected 'Delta River Logistics Ltd'
* `classic_single_2.pdf` supplier_name: predicted 'Saffron Kitchen Supplies Ltd                INVOICE', expected 'Saffron Kitchen Supplies Ltd'
* `classic_credit.pdf` supplier_name: predicted 'Kestrel Engineering GmbH             CREDIT NOTE', expected 'Kestrel Engineering GmbH'
* `classic_credit.pdf` line_items: not found ["('steel shelving unit', Decimal('25'), Decimal('-1844.01'), Decimal('-46100.25'))"]; extra ["('steel shelving', Decimal('25'), Decimal('-1844.01'), Decimal('-46100.25'))"]
* `classic_missing_tax.pdf` supplier_name: predicted 'Lumen Print & Pack Co.                    INVOICE', expected 'Lumen Print & Pack Co.'
* `classic_missing_customer_date.pdf` supplier_name: predicted 'Granite Peak Hardware Corp                 INVOICE', expected 'Granite Peak Hardware Corp'
* `classic_missing_currency_subtotal.pdf` supplier_name: predicted 'Blue Harbor Supplies LLC                   INVOICE', expected 'Blue Harbor Supplies LLC'
* `classic_missing_currency_subtotal.pdf` line_items: not found ["('steel shelving unit model 243', Decimal('5'), Decimal('2653.97'), Decimal('13269.85'))"]; extra []
* `classic_multi3.pdf` supplier_name: predicted 'Kestrel Engineering GmbH                  INVOICE', expected 'Kestrel Engineering GmbH'
* `classic_multi3.pdf` line_items: not found ["('steel shelving unit model 133', Decimal('40'), Decimal('4602.28'), Decimal('184091.20'))"]; extra []
* `classic_multi3.pdf` supplier_name: predicted 'Orchid Textiles Limited                    INVOICE', expected 'Orchid Textiles Limited'
* `classic_multi3.pdf` supplier_name: predicted 'Granite Peak Hardware Corp                 INVOICE', expected 'Granite Peak Hardware Corp'
* `classic_multi3.pdf` line_items: not found ["('steel shelving unit model 321', Decimal('3'), Decimal('614.99'), Decimal('1844.97'))"]; extra []
* `classic_longtable.pdf` supplier_name: predicted 'Meridian Foods Pvt Ltd                    INVOICE', expected 'Meridian Foods Pvt Ltd'
* `classic_longtable.pdf` line_items: not found ["('steel shelving unit', Decimal('5'), Decimal('3911.18'), Decimal('19555.90'))", "('steel shelving unit', Decimal('10'), Decimal('1816.39'), Decimal('18163.90'))"]; extra ["('steel shelving', Decimal('5'), Decimal('3911.18'), Decimal('19555.90'))", "('steel shelving', Decimal('10'), Decimal('1816.39'), Decimal('18163.90'))"]
* `classic_scan0__scan_clean.pdf` supplier_name: predicted 'Summit Office Systems Inc INVOICE', expected 'Summit Office Systems Inc'
* `classic_scan0__scan_noise.pdf` supplier_name: predicted 'Saffron Kitchen Supplies Ltd INVOICE', expected 'Saffron Kitchen Supplies Ltd'
* `classic_scan0__scan_noise.pdf` line_items: not found ["('steel shelving unit', Decimal('5'), Decimal('1315.71'), Decimal('6578.55'))", "('rice bran oil 5l', Decimal('40'), Decimal('251.69'), Decimal('10067.60'))"]; extra ["('steel shelving', Decimal('5'), Decimal('1315.71'), Decimal('6578.55'))", "('rice bran oil sl', Decimal('40'), Decimal('251.69'), Decimal('10067.60'))"]
* `classic_scan0__scan_rotate.pdf` line_items: not found ["('steel shelving unit', Decimal('1'), Decimal('64.68'), Decimal('64.68'))"]; extra ["('steel shelving', Decimal('1'), Decimal('64.68'), Decimal('64.68'))"]
* `classic_scan0__scan_combined.pdf` supplier_name: predicted 'Orchid Textiles Limited INVOICE', expected 'Orchid Textiles Limited'
* `classic_scan0__scan_combined.pdf` line_items: not found ["('toner cartridge black model 220', Decimal('3.5'), Decimal('2238.21'), Decimal('7833.74'))"]; extra ["('toner cartridge black model 220', Decimal('35'), Decimal('2238.21'), Decimal('7833.74'))"]
* `item_rate_single_0.pdf` supplier_name: predicted 'Northwind Traders Ltd                    INVOICE', expected 'Northwind Traders Ltd'
* `item_rate_single_0.pdf` line_items: not found ["('thermal paper rolls', Decimal('40'), Decimal('1095.41'), Decimal('43816.40'))", "('whiteboard markers model 948', Decimal('5'), Decimal('935.67'), Decimal('4678.35'))"]; extra ["('thermal paper rolls', Decimal('1095.41'), Decimal('40'), Decimal('43816.40'))", "('whiteboard markers model 948', Decimal('935.67'), Decimal('5'), Decimal('4678.35'))"]
