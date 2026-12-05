# Independent evaluation: m8_heldout2_first

Provider `rule_based`, Python 3.13.18, 52 documents, 20.5 s total, peak RSS 366.6 MB.

**SYNTHETIC documents written by the same author as the extractor; independent in code/vocabulary, not authorship.** Scores are strict: all fields of a line item must match; a null label requires a null prediction.

| Group | Docs | Success | Seg. recall | Field acc. | Invented | Line-item P / R | Invoices exact | Flagged | Errors unflagged | s/page |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 52 | 100.0% | 100.0% | 80.8% | 1 | 63.6% / 46.8% | 0.0% | 47 | 13 | 0.315 |
| HELDOUT | 52 | 100.0% | 100.0% | 80.8% | 1 | 63.6% / 46.8% | 0.0% | 47 | 13 | 0.315 |
| cond:digital | 36 | 100.0% | 100.0% | 81.8% | 1 | 67.0% / 50.7% | 0.0% | 34 | 10 | 0.022 |
| cond:scan | 16 | 100.0% | 100.0% | 78.1% | 0 | 47.9% / 31.1% | 0.0% | 13 | 3 | 1.212 |
| cond:scan_clean | 4 | 100.0% | 100.0% | 81.2% | 0 | 69.2% / 47.4% | 0.0% | 3 | 1 | 0.527 |
| cond:scan_combined | 4 | 100.0% | 100.0% | 81.2% | 0 | 25.0% / 17.6% | 0.0% | 3 | 1 | 2.058 |
| cond:scan_noise | 4 | 100.0% | 100.0% | 68.8% | 0 | 50.0% / 26.3% | 0.0% | 4 | 0 | 1.686 |
| cond:scan_rotate | 4 | 100.0% | 100.0% | 81.2% | 0 | 46.2% / 31.6% | 0.0% | 3 | 1 | 0.575 |
| kind:34 line items | 4 | 100.0% | 100.0% | 81.2% | 0 | 67.0% / 49.3% | 0.0% | 3 | 1 | 0.034 |
| kind:credit | 4 | 100.0% | 100.0% | 81.2% | 0 | 66.7% / 50.0% | 0.0% | 3 | 1 | 0.018 |
| kind:missing | 12 | 100.0% | 100.0% | 83.3% | 1 | 63.9% / 47.9% | 0.0% | 10 | 2 | 0.026 |
| kind:single invoice | 28 | 100.0% | 100.0% | 79.5% | 0 | 61.1% / 42.6% | 0.0% | 22 | 6 | 0.702 |
| kind:three invoices | 4 | 100.0% | 100.0% | 81.2% | 0 | 59.4% / 50.0% | 0.0% | 9 | 3 | 0.011 |
| style:h2_bd_name | 13 | 100.0% | 100.0% | 86.7% | 0 | 95.7% / 90.9% | 0.0% | 15 | 0 | 0.282 |
| style:h2_ordered | 13 | 100.0% | 100.0% | 98.3% | 0 | 0.0% / 0.0% | 0.0% | 2 | 13 | 0.324 |
| style:h2_paren_currency | 13 | 100.0% | 100.0% | 86.7% | 0 | 94.3% / 92.2% | 0.0% | 15 | 0 | 0.318 |
| style:h2_wholesale | 13 | 100.0% | 100.0% | 51.7% | 1 | None% / 0.0% | 0.0% | 15 | 0 | 0.335 |

## Per-field accuracy (ALL)

| Field | Accuracy |
|---|---|
| invoice_number | 50.0% |
| invoice_date | 100.0% |
| supplier_name | 75.0% |
| customer_name | 73.3% |
| subtotal | 75.0% |
| tax | 73.3% |
| total | 100.0% |
| currency | 100.0% |

## First error examples

* `h2_wholesale_single_0.pdf` supplier_name: predicted 'Registered Office: Blue Harbor Supplies LLC', expected 'Blue Harbor Supplies LLC'
* `h2_wholesale_single_0.pdf` customer_name: predicted 'None', expected 'Greenfield Clinic Ltd'
* `h2_wholesale_single_0.pdf` subtotal: predicted 'None', expected '99554.57'
* `h2_wholesale_single_0.pdf` tax: predicted '99554.57', expected '9955.46'
* `h2_wholesale_single_0.pdf` line_items: not found ["('whiteboard markers', Decimal('1'), Decimal('502.65'), Decimal('502.65'))", "('ceramic floor tiles', Decimal('10'), Decimal('3369.45'), Decimal('33694.50'))"]; extra []
* `h2_wholesale_single_1.pdf` supplier_name: predicted 'Registered Office: Delta River Logistics Ltd', expected 'Delta River Logistics Ltd'
* `h2_wholesale_single_1.pdf` customer_name: predicted 'None', expected 'Greenfield Clinic Ltd'
* `h2_wholesale_single_1.pdf` subtotal: predicted 'None', expected '78728.31'
* `h2_wholesale_single_1.pdf` tax: predicted '78728.31', expected '7872.83'
* `h2_wholesale_single_1.pdf` line_items: not found ["('toner cartridge black model 160', Decimal('10'), Decimal('4041.96'), Decimal('40419.60'))", "('whiteboard markers', Decimal('3'), Decimal('2440.17'), Decimal('7320.51'))"]; extra []
* `h2_wholesale_single_2.pdf` supplier_name: predicted 'Registered Office: Blue Harbor Supplies LLC', expected 'Blue Harbor Supplies LLC'
* `h2_wholesale_single_2.pdf` customer_name: predicted 'None', expected 'Everline Pharmacy'
* `h2_wholesale_single_2.pdf` subtotal: predicted 'None', expected '248511.37'
* `h2_wholesale_single_2.pdf` tax: predicted '248511.37', expected '24851.14'
* `h2_wholesale_single_2.pdf` line_items: not found ["('steel shelving unit model 653', Decimal('40'), Decimal('974.6'), Decimal('38984.00'))", "('safety gloves (pair) model 533', Decimal('10'), Decimal('1913.84'), Decimal('19138.40'))"]; extra []
* `h2_wholesale_credit.pdf` supplier_name: predicted 'Registered Office: Summit Office Systems Inc', expected 'Summit Office Systems Inc'
* `h2_wholesale_credit.pdf` customer_name: predicted 'None', expected 'Dune Valley Hotel'
* `h2_wholesale_credit.pdf` subtotal: predicted 'None', expected '-79912.08'
* `h2_wholesale_credit.pdf` tax: predicted '-79912.08', expected '-7991.21'
* `h2_wholesale_credit.pdf` line_items: not found ["('copper wire 2.5mm', Decimal('10'), Decimal('-518.83'), Decimal('-5188.30'))", "('toner cartridge black model 221', Decimal('12'), Decimal('-394.94'), Decimal('-4739.28'))"]; extra []
* `h2_wholesale_missing_tax.pdf` supplier_name: predicted 'Registered Office: Northwind Traders Ltd', expected 'Northwind Traders Ltd'
* `h2_wholesale_missing_tax.pdf` customer_name: predicted 'None', expected 'Dune Valley Hotel'
* `h2_wholesale_missing_tax.pdf` subtotal: predicted 'None', expected '97599.19'
* `h2_wholesale_missing_tax.pdf` tax: predicted '97599.19', expected None
* `h2_wholesale_missing_tax.pdf` line_items: not found ["('thermal paper rolls', Decimal('5'), Decimal('559.49'), Decimal('2797.45'))", "('whiteboard markers', Decimal('3'), Decimal('4772.04'), Decimal('14316.12'))"]; extra []
