# Independent evaluation: m8_heldout1_after_tuning

Provider `rule_based`, Python 3.13.18, 65 documents, 32.4 s total, peak RSS 396.2 MB.

**SYNTHETIC documents written by the same author as the extractor; independent in code/vocabulary, not authorship.** Scores are strict: all fields of a line item must match; a null label requires a null prediction.

| Group | Docs | Success | Seg. recall | Field acc. | Invented | Line-item P / R | Invoices exact | Flagged | Errors unflagged | s/page |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 65 | 100.0% | 100.0% | 98.8% | 0 | 90.4% / 90.4% | 80.0% | 29 | 5 | 0.399 |
| HELDOUT | 65 | 100.0% | 100.0% | 98.8% | 0 | 90.4% / 90.4% | 80.0% | 29 | 5 | 0.399 |
| cond:digital | 45 | 100.0% | 100.0% | 100.0% | 0 | 99.5% / 99.5% | 98.2% | 16 | 0 | 0.022 |
| cond:scan | 20 | 100.0% | 100.0% | 95.6% | 0 | 53.8% / 53.8% | 30.0% | 13 | 5 | 1.55 |
| cond:scan_clean | 5 | 100.0% | 100.0% | 100.0% | 0 | 69.6% / 69.6% | 60.0% | 2 | 2 | 0.529 |
| cond:scan_combined | 5 | 100.0% | 100.0% | 95.0% | 0 | 53.8% / 53.8% | 0.0% | 4 | 1 | 2.786 |
| cond:scan_noise | 5 | 100.0% | 100.0% | 87.5% | 0 | 30.4% / 30.4% | 0.0% | 5 | 0 | 2.313 |
| cond:scan_rotate | 5 | 100.0% | 100.0% | 100.0% | 0 | 61.9% / 61.9% | 60.0% | 2 | 2 | 0.57 |
| kind:34 line items | 5 | 100.0% | 100.0% | 100.0% | 0 | 98.8% / 98.8% | 80.0% | 1 | 0 | 0.035 |
| kind:credit | 5 | 100.0% | 100.0% | 100.0% | 0 | 100.0% / 100.0% | 100.0% | 1 | 0 | 0.021 |
| kind:missing | 15 | 100.0% | 100.0% | 100.0% | 0 | 100.0% / 100.0% | 100.0% | 8 | 0 | 0.018 |
| kind:single invoice | 35 | 100.0% | 100.0% | 97.5% | 0 | 75.0% / 75.0% | 60.0% | 16 | 5 | 0.895 |
| kind:three invoices | 5 | 100.0% | 100.0% | 100.0% | 0 | 100.0% / 100.0% | 100.0% | 3 | 0 | 0.017 |
| style:h_bd_bill | 13 | 100.0% | 100.0% | 99.2% | 0 | 92.9% / 92.9% | 80.0% | 4 | 1 | 0.393 |
| style:h_compact | 13 | 100.0% | 100.0% | 99.2% | 0 | 96.6% / 96.6% | 86.7% | 5 | 0 | 0.332 |
| style:h_eu_discount | 13 | 100.0% | 100.0% | 97.5% | 0 | 90.9% / 90.9% | 80.0% | 15 | 0 | 0.381 |
| style:h_service | 13 | 100.0% | 100.0% | 99.2% | 0 | 93.3% / 93.3% | 80.0% | 3 | 1 | 0.456 |
| style:h_trade | 13 | 100.0% | 100.0% | 99.2% | 0 | 79.6% / 79.6% | 73.3% | 2 | 3 | 0.437 |

## Per-field accuracy (ALL)

| Field | Accuracy |
|---|---|
| invoice_number | 94.7% |
| invoice_date | 100.0% |
| supplier_name | 100.0% |
| customer_name | 100.0% |
| subtotal | 100.0% |
| tax | 96.0% |
| total | 100.0% |
| currency | 100.0% |

## First error examples

* `h_trade_scan0__scan_clean.pdf` line_items: not found ["('steel shelving unit model 976', Decimal('5'), Decimal('3441.95'), Decimal('17209.75'))", "('safety gloves (pair) model 544', Decimal('25'), Decimal('371.52'), Decimal('9288.00'))"]; extra ["('d7285 steel shelving unit model 976', Decimal('5'), Decimal('3441.95'), Decimal('17209.75'))", "('f7541 safety gloves (pair) model 544', Decimal('25'), Decimal('371.52'), Decimal('9288.00'))"]
* `h_trade_scan0__scan_noise.pdf` tax: predicted '245556', expected '2455.56'
* `h_trade_scan0__scan_noise.pdf` line_items: not found ["('thermal paper rolls', Decimal('3'), Decimal('1652.78'), Decimal('4958.34'))", "('toner cartridge black model 693', Decimal('3.5'), Decimal('1353.81'), Decimal('4738.34'))"]; extra ["('a1782 thermal paper rolls', Decimal('3'), Decimal('1652.78'), Decimal('4958.34'))", "('h9149 toner cartridge black model 693', Decimal('3.5'), Decimal('1353.81'), Decimal('4738.34'))"]
* `h_trade_scan0__scan_rotate.pdf` line_items: not found ["('steel shelving unit model 726', Decimal('2'), Decimal('4687.23'), Decimal('9374.46'))", "('packing tape 48mm', Decimal('2'), Decimal('1230.66'), Decimal('2461.32'))"]; extra ["('e6948 steel shelving unit model 726', Decimal('2'), Decimal('4687.23'), Decimal('9374.46'))", "('e6203 packing tape 48mm', Decimal('2'), Decimal('1230.66'), Decimal('2461.32'))"]
* `h_trade_scan0__scan_combined.pdf` line_items: not found ["('rice bran oil 5l', Decimal('40'), Decimal('3142.24'), Decimal('125689.60'))", "('safety gloves (pair) model 316', Decimal('12'), Decimal('1817.37'), Decimal('21808.44'))"]; extra ["('e9893 rice bran oil 5l', Decimal('40'), Decimal('3142.24'), Decimal('125689.60'))", "('a4194 safety gloves (pair) model 316', Decimal('12'), Decimal('1817.37'), Decimal('21808.44'))"]
* `h_service_scan0__scan_clean.pdf` line_items: not found ["('professional consulting services: process review, stakeholder workshops and written recommendations report', Decimal('2'), Decimal('1167.63'), Decimal('2335.26'))", "('professional consulting services: process review, stakeholder workshops and written recommendations report', Decimal('5'), Decimal('1668.25'), Decimal('8341.25'))"]; extra ["('professional consulting services: process review, stakeholder workshops and written recommendations report', None, Decimal('1167.63'), Decimal('2335.26'))", "('professional consulting services: process review, stakeholder workshops and written recommendations report', None, Decimal('1668.25'), Decimal('8341.25'))"]
* `h_service_scan0__scan_noise.pdf` line_items: not found ["('corrugated shipping cartons, double wall, printed two colour logo, flat packed, minimum order bundle', Decimal('1.5'), Decimal('3261.1'), Decimal('4891.65'))", "('corrugated shipping cartons, double wall, printed two colour logo, flat packed, minimum order bundle', Decimal('5'), Decimal('4018.57'), Decimal('20092.85'))"]; extra ["('corrugated shipping cartons, double wall, printed two colour logo, flat packed, minimum order bundle', Decimal('15'), Decimal('3261.10'), Decimal('4891.65'))", "('corrugated shipping cartons, double wall, printed two colour logo. flat packed, minimum order bundie', Decimal('5'), Decimal('4018.57'), Decimal('20092.85'))"]
* `h_service_scan0__scan_combined.pdf` invoice_number: predicted 'Sl-2026-28511', expected 'SI-2026-28511'
* `h_service_scan0__scan_combined.pdf` line_items: not found ["('network cabling installation per floor, including patch panels, labelling and certification testing', Decimal('12'), Decimal('339.38'), Decimal('4072.56'))"]; extra ["('network cabling installation per floor, including patch aa panels, labelling and certification testing', None, Decimal('339.38'), Decimal('4072.56'))"]
* `h_bd_bill_scan0__scan_noise.pdf` invoice_number: predicted 'S1-2026-29074', expected 'SI-2026-29074'
* `h_bd_bill_scan0__scan_noise.pdf` line_items: not found ["('cotton fabric per metre', Decimal('1.5'), Decimal('4374.32'), Decimal('6561.48'))", "('packing tape 48mm model 395', Decimal('1'), Decimal('2599.78'), Decimal('2599.78'))"]; extra ["('cotton fabric per metre', Decimal('1.5'), Decimal('4374.32'), Decimal('656148'))", "('packing tape 48mm model 395', Decimal('1'), Decimal('2599.78'), Decimal('259978'))"]
* `h_bd_bill_scan0__scan_rotate.pdf` line_items: not found ["('toner cartridge black model 901', Decimal('3'), Decimal('3639.07'), Decimal('10917.21'))", "('led panel light 40w model 188', Decimal('5'), Decimal('1800.02'), Decimal('9000.10'))"]; extra ["('toner cartridge black model', Decimal('3'), Decimal('3639.07'), Decimal('10917.21'))", "('led panel light 40w model', Decimal('5'), Decimal('1800.02'), Decimal('9000.10'))"]
* `h_bd_bill_scan0__scan_combined.pdf` line_items: not found ["('packing tape 48mm', Decimal('1'), Decimal('593.4'), Decimal('593.40'))", "('steel shelving unit', Decimal('1.5'), Decimal('860.29'), Decimal('1290.44'))"]; extra ["('packing tape 48mm if', None, Decimal('593.40'), Decimal('593.40'))", "('steel shelving unit', Decimal('5'), Decimal('860.29'), Decimal('1290.44'))"]
* `h_eu_discount_longtable.pdf` line_items: not found ["('industrial grade stainless steel kitchen preparation table with undershelf and adjustable feet, 180cm', Decimal('2'), Decimal('3407.85'), Decimal('6815.70'))", "('network cabling installation per floor, including patch panels, labelling and certification testing', Decimal('1'), Decimal('1385.31'), Decimal('1246.78'))"]; extra ["('preparation table with undershelf and adjustable feet, 180cm', Decimal('2'), Decimal('3407.85'), Decimal('6815.70'))", "('including patch panels, labelling and certification testing', Decimal('1'), Decimal('1385.31'), Decimal('1246.78'))"]
* `h_eu_discount_scan0__scan_noise.pdf` invoice_number: predicted 'S1-2026-99931', expected 'SI-2026-99931'
* `h_eu_discount_scan0__scan_noise.pdf` tax: predicted '3268860', expected '32688.60'
* `h_eu_discount_scan0__scan_noise.pdf` line_items: not found ["('packing tape 48mm', Decimal('1'), Decimal('77.31'), Decimal('77.31'))", "('steel shelving unit model 273', Decimal('25'), Decimal('165.69'), Decimal('4142.25'))"]; extra ["('packing tape 48mm -', None, Decimal('1'), Decimal('77.31'))", "('steel shelving unit model 273 -', None, Decimal('25'), Decimal('4142.25'))"]
* `h_eu_discount_scan0__scan_combined.pdf` invoice_number: predicted 'None', expected 'BN-2025-24243'
* `h_eu_discount_scan0__scan_combined.pdf` line_items: not found ["('cotton fabric per metre model 288', Decimal('5'), Decimal('1272.51'), Decimal('6362.55'))", "('corrugated shipping cartons, double wall, printed two colour logo, flat packed, minimum order bundle', Decimal('5'), Decimal('1028.97'), Decimal('5144.85'))"]; extra ["('cotton fabric per metre model 288 1.272)51 :', Decimal('5'), None, Decimal('6362.55'))", "('corrugated shipping cartons, double wall, printed two colour logo, flat packed, minimum order bundle', Decimal('7'), Decimal('1028.97'), Decimal('5144.85'))"]
* `h_compact_scan0__scan_noise.pdf` tax: predicted 'None', expected '11600.46'
* `h_compact_scan0__scan_noise.pdf` line_items: not found ["('led panel light 40w model 845', Decimal('5'), Decimal('3895.23'), Decimal('19476.15'))", "('usb-c charging cable', Decimal('25'), Decimal('3215.29'), Decimal('80382.25'))"]; extra ["('led panel ight 40w model 845', Decimal('5'), Decimal('3895.23'), Decimal('19476.15'))", "('usb-c charging cable', Decimal('25'), Decimal('321529'), Decimal('80382.25'))"]
* `h_compact_scan0__scan_combined.pdf` line_items: not found ["('ceramic floor tiles', Decimal('2.5'), Decimal('1791.05'), Decimal('4477.63'))"]; extra ["('ceramic floor tiles', Decimal('25'), Decimal('1791.05'), Decimal('4477.63'))"]
