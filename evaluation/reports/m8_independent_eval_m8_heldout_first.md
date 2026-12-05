# Independent evaluation: m8_heldout_first

Provider `rule_based`, Python 3.13.18, 65 documents, 25.8 s total, peak RSS 396.2 MB.

**SYNTHETIC documents written by the same author as the extractor; independent in code/vocabulary, not authorship.** Scores are strict: all fields of a line item must match; a null label requires a null prediction.

| Group | Docs | Success | Seg. recall | Field acc. | Invented | Line-item P / R | Invoices exact | Flagged | Errors unflagged | s/page |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 65 | 100.0% | 100.0% | 77.0% | 1 | 53.7% / 37.2% | 0.0% | 63 | 12 | 0.318 |
| HELDOUT | 65 | 100.0% | 100.0% | 77.0% | 1 | 53.7% / 37.2% | 0.0% | 63 | 12 | 0.318 |
| cond:digital | 45 | 100.0% | 100.0% | 78.2% | 1 | 57.6% / 39.2% | 0.0% | 45 | 10 | 0.02 |
| cond:scan | 20 | 100.0% | 100.0% | 73.8% | 0 | 39.1% / 29.0% | 0.0% | 18 | 2 | 1.226 |
| cond:scan_clean | 5 | 100.0% | 100.0% | 77.5% | 0 | 53.3% / 34.8% | 0.0% | 4 | 1 | 0.506 |
| cond:scan_combined | 5 | 100.0% | 100.0% | 72.5% | 0 | 40.0% / 30.8% | 0.0% | 5 | 0 | 2.182 |
| cond:scan_noise | 5 | 100.0% | 100.0% | 67.5% | 0 | 33.3% / 26.1% | 0.0% | 5 | 0 | 1.691 |
| cond:scan_rotate | 5 | 100.0% | 100.0% | 77.5% | 0 | 31.2% / 23.8% | 0.0% | 4 | 1 | 0.527 |
| kind:34 line items | 5 | 100.0% | 100.0% | 77.5% | 0 | 64.8% / 40.0% | 0.0% | 4 | 1 | 0.027 |
| kind:credit | 5 | 100.0% | 100.0% | 77.5% | 0 | 50.0% / 40.0% | 0.0% | 4 | 1 | 0.022 |
| kind:missing | 15 | 100.0% | 100.0% | 80.0% | 1 | 55.8% / 40.0% | 0.0% | 13 | 2 | 0.023 |
| kind:single invoice | 35 | 100.0% | 100.0% | 75.4% | 0 | 46.9% / 34.9% | 0.0% | 30 | 5 | 0.71 |
| kind:three invoices | 5 | 100.0% | 100.0% | 77.5% | 0 | 44.7% / 31.5% | 0.0% | 12 | 3 | 0.011 |
| style:h_bd_bill | 13 | 100.0% | 100.0% | 85.8% | 0 | 91.9% / 92.9% | 0.0% | 15 | 0 | 0.295 |
| style:h_compact | 13 | 100.0% | 100.0% | 51.7% | 1 | 73.0% / 96.6% | 0.0% | 15 | 0 | 0.393 |
| style:h_eu_discount | 13 | 100.0% | 100.0% | 85.8% | 0 | None% / 0.0% | 0.0% | 3 | 12 | 0.301 |
| style:h_service | 13 | 100.0% | 100.0% | 87.5% | 0 | 0.0% / 0.0% | 0.0% | 15 | 0 | 0.305 |
| style:h_trade | 13 | 100.0% | 100.0% | 74.2% | 0 | 0.0% / 0.0% | 0.0% | 15 | 0 | 0.298 |

## Per-field accuracy (ALL)

| Field | Accuracy |
|---|---|
| invoice_number | 36.0% |
| invoice_date | 100.0% |
| supplier_name | 100.0% |
| customer_name | 81.3% |
| subtotal | 81.3% |
| tax | 78.7% |
| total | 40.0% |
| currency | 98.7% |

## First error examples

* `h_trade_single_0.pdf` invoice_number: predicted 'None', expected 'INV-2026-98625'
* `h_trade_single_0.pdf` total: predicted 'None', expected '142623.51'
* `h_trade_single_0.pdf` line_items: not found ["('steel shelving unit model 562', Decimal('25'), Decimal('401.86'), Decimal('10046.50'))", "('led panel light 40w', Decimal('10'), Decimal('638.95'), Decimal('6389.50'))"]; extra ["('shelving unit model 562', Decimal('25'), Decimal('401.86'), Decimal('10046.50'))", "('panel light 40w', Decimal('10'), Decimal('638.95'), Decimal('6389.50'))"]
* `h_trade_single_1.pdf` invoice_number: predicted 'None', expected 'BN-2025-21593'
* `h_trade_single_1.pdf` total: predicted 'None', expected '196660.50'
* `h_trade_single_1.pdf` line_items: not found ["('usb-c charging cable', Decimal('12'), Decimal('3999.16'), Decimal('47989.92'))", "('ceramic floor tiles model 721', Decimal('25'), Decimal('3313.46'), Decimal('82836.50'))"]; extra ["('charging cable', Decimal('12'), Decimal('3999.16'), Decimal('47989.92'))", "('floor tiles model 721', Decimal('25'), Decimal('3313.46'), Decimal('82836.50'))"]
* `h_trade_single_2.pdf` invoice_number: predicted 'None', expected 'SI-2024-31979'
* `h_trade_single_2.pdf` total: predicted 'None', expected '247238.68'
* `h_trade_single_2.pdf` line_items: not found ["('usb-c charging cable model 348', Decimal('40'), Decimal('3980.54'), Decimal('159221.60'))", "('safety gloves (pair)', Decimal('2'), Decimal('4404.85'), Decimal('8809.70'))"]; extra ["('charging cable model 348', Decimal('40'), Decimal('3980.54'), Decimal('159221.60'))", "('gloves (pair)', Decimal('2'), Decimal('4404.85'), Decimal('8809.70'))"]
* `h_trade_credit.pdf` invoice_number: predicted 'None', expected 'CN-2024-9300'
* `h_trade_credit.pdf` total: predicted 'None', expected '-163352.86'
* `h_trade_credit.pdf` line_items: not found ["('ceramic floor tiles', Decimal('25'), Decimal('-2557.92'), Decimal('-63948.00'))", "('ceramic floor tiles model 223', Decimal('10'), Decimal('-2309.22'), Decimal('-23092.20'))"]; extra ["('floor tiles', Decimal('25'), Decimal('-2557.92'), Decimal('-63948.00'))", "('floor tiles model 223', Decimal('10'), Decimal('-2309.22'), Decimal('-23092.20'))"]
* `h_trade_missing_tax.pdf` invoice_number: predicted 'None', expected 'A-2024-55247'
* `h_trade_missing_tax.pdf` total: predicted 'None', expected '31679.33'
* `h_trade_missing_tax.pdf` line_items: not found ["('led panel light 40w model 458', Decimal('2'), Decimal('2554.3'), Decimal('5108.60'))", "('copper wire 2.5mm model 378', Decimal('2.5'), Decimal('2396.53'), Decimal('5991.33'))"]; extra ["('panel light 40w model 458', Decimal('2'), Decimal('2554.30'), Decimal('5108.60'))", "('wire 2.5mm model 378', Decimal('2.5'), Decimal('2396.53'), Decimal('5991.33'))"]
* `h_trade_missing_customer_date.pdf` invoice_number: predicted 'None', expected 'INV-2026-29526'
* `h_trade_missing_customer_date.pdf` total: predicted 'None', expected '132131.15'
* `h_trade_missing_customer_date.pdf` line_items: not found ["('toner cartridge black model 295', Decimal('5'), Decimal('3806.11'), Decimal('19030.55'))", "('safety gloves (pair) model 425', Decimal('2'), Decimal('3000.88'), Decimal('6001.76'))"]; extra ["('cartridge black model 295', Decimal('5'), Decimal('3806.11'), Decimal('19030.55'))", "('gloves (pair) model 425', Decimal('2'), Decimal('3000.88'), Decimal('6001.76'))"]
* `h_trade_missing_currency_subtotal.pdf` invoice_number: predicted 'None', expected 'A-2024-29996'
* `h_trade_missing_currency_subtotal.pdf` total: predicted 'None', expected '52255.45'
* `h_trade_missing_currency_subtotal.pdf` line_items: not found ["('cotton fabric per metre', Decimal('1'), Decimal('4386.4'), Decimal('4386.40'))", "('whiteboard markers', Decimal('2'), Decimal('1202.93'), Decimal('2405.86'))"]; extra ["('fabric per metre', Decimal('1'), Decimal('4386.40'), Decimal('4386.40'))", "('markers', Decimal('2'), Decimal('1202.93'), Decimal('2405.86'))"]
* `h_trade_multi3.pdf` invoice_number: predicted 'None', expected 'BN-2025-81838'
* `h_trade_multi3.pdf` total: predicted 'None', expected '124055.76'
* `h_trade_multi3.pdf` line_items: not found ["('rice bran oil 5l model 264', Decimal('5'), Decimal('3941.8'), Decimal('19709.00'))", "('ceramic floor tiles', Decimal('5'), Decimal('2172.55'), Decimal('10862.75'))"]; extra ["('bran oil 5l model 264', Decimal('5'), Decimal('3941.80'), Decimal('19709.00'))", "('floor tiles', Decimal('5'), Decimal('2172.55'), Decimal('10862.75'))"]
* `h_trade_multi3.pdf` invoice_number: predicted 'None', expected 'BN-2025-52173'
