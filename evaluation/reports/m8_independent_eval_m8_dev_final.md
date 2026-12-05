# Independent evaluation: m8_dev_final

Provider `rule_based`, Python 3.13.18, 104 documents, 49.4 s total, peak RSS 484.5 MB.

**SYNTHETIC documents written by the same author as the extractor; independent in code/vocabulary, not authorship.** Scores are strict: all fields of a line item must match; a null label requires a null prediction.

| Group | Docs | Success | Seg. recall | Field acc. | Invented | Line-item P / R | Invoices exact | Flagged | Errors unflagged | s/page |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 104 | 100.0% | 100.0% | 99.9% | 0 | 94.0% / 93.7% | 85.8% | 27 | 9 | 0.385 |
| cond:digital | 72 | 100.0% | 100.0% | 100.0% | 0 | 100.0% / 100.0% | 100.0% | 18 | 0 | 0.025 |
| cond:scan | 32 | 100.0% | 100.0% | 99.6% | 0 | 68.8% / 67.8% | 46.9% | 9 | 9 | 1.465 |
| cond:scan_clean | 8 | 100.0% | 100.0% | 100.0% | 0 | 64.5% / 60.6% | 50.0% | 1 | 4 | 0.582 |
| cond:scan_combined | 8 | 100.0% | 100.0% | 100.0% | 0 | 74.4% / 74.4% | 37.5% | 4 | 1 | 2.538 |
| cond:scan_noise | 8 | 100.0% | 100.0% | 98.4% | 0 | 48.4% / 48.4% | 37.5% | 3 | 2 | 2.168 |
| cond:scan_rotate | 8 | 100.0% | 100.0% | 100.0% | 0 | 82.5% / 82.5% | 62.5% | 1 | 2 | 0.573 |
| kind:34 line items | 8 | 100.0% | 100.0% | 100.0% | 0 | 100.0% / 100.0% | 100.0% | 1 | 0 | 0.046 |
| kind:credit | 8 | 100.0% | 100.0% | 100.0% | 0 | 100.0% / 100.0% | 100.0% | 0 | 0 | 0.02 |
| kind:missing | 24 | 100.0% | 100.0% | 100.0% | 0 | 100.0% / 100.0% | 100.0% | 12 | 0 | 0.021 |
| kind:single invoice | 56 | 100.0% | 100.0% | 99.8% | 0 | 82.7% / 82.1% | 69.6% | 12 | 9 | 0.848 |
| kind:three invoices | 8 | 100.0% | 100.0% | 100.0% | 0 | 100.0% / 100.0% | 100.0% | 2 | 0 | 0.018 |
| style:bd_vat | 13 | 100.0% | 100.0% | 100.0% | 0 | 97.8% / 97.8% | 93.3% | 3 | 0 | 0.387 |
| style:classic | 13 | 100.0% | 100.0% | 100.0% | 0 | 92.4% / 92.4% | 86.7% | 2 | 1 | 0.333 |
| style:euro | 13 | 100.0% | 100.0% | 100.0% | 0 | 100.0% / 100.0% | 100.0% | 2 | 0 | 0.402 |
| style:extra_cols | 13 | 100.0% | 100.0% | 100.0% | 0 | 92.3% / 92.3% | 80.0% | 13 | 0 | 0.39 |
| style:item_rate | 13 | 100.0% | 100.0% | 100.0% | 0 | 95.7% / 95.7% | 86.7% | 2 | 1 | 0.343 |
| style:two_col | 13 | 100.0% | 100.0% | 99.2% | 0 | 93.1% / 93.1% | 80.0% | 3 | 1 | 0.388 |
| style:wrapped_middle | 13 | 100.0% | 100.0% | 100.0% | 0 | 92.3% / 90.3% | 80.0% | 1 | 3 | 0.33 |
| style:wrapped_top | 13 | 100.0% | 100.0% | 100.0% | 0 | 88.5% / 88.5% | 80.0% | 1 | 3 | 0.51 |

## Per-field accuracy (ALL)

| Field | Accuracy |
|---|---|
| invoice_number | 100.0% |
| invoice_date | 100.0% |
| supplier_name | 100.0% |
| customer_name | 100.0% |
| subtotal | 100.0% |
| tax | 100.0% |
| total | 100.0% |
| currency | 99.2% |

## First error examples

* `classic_scan0__scan_noise.pdf` line_items: not found ["('steel shelving unit', Decimal('5'), Decimal('1315.71'), Decimal('6578.55'))", "('thermal paper rolls', Decimal('2'), Decimal('3501.58'), Decimal('7003.16'))"]; extra ["('steel shelving unit', None, Decimal('5'), Decimal('6578.55'))", "('thermal paper rolls', None, Decimal('2'), Decimal('7003.16'))"]
* `classic_scan0__scan_combined.pdf` line_items: not found ["('toner cartridge black model 220', Decimal('3.5'), Decimal('2238.21'), Decimal('7833.74'))"]; extra ["('toner cartridge black model 220', Decimal('35'), Decimal('2238.21'), Decimal('7833.74'))"]
* `item_rate_scan0__scan_clean.pdf` line_items: not found ["('thermal paper rolls model 249', Decimal('1.5'), Decimal('2641.37'), Decimal('3962.06'))", "('safety gloves (pair) model 538', Decimal('10'), Decimal('2774.05'), Decimal('27740.50'))"]; extra ["('thermal paper rolls model', Decimal('1.5'), Decimal('2641.37'), Decimal('3962.06'))", "('safety gloves (pair) model', Decimal('10'), Decimal('2774.05'), Decimal('27740.50'))"]
* `item_rate_scan0__scan_noise.pdf` line_items: not found ["('steel shelving unit', Decimal('4.5'), Decimal('4189.5'), Decimal('18852.75'))"]; extra ["('steel shelving unit', Decimal('45'), Decimal('4189.50'), Decimal('18852.75'))"]
* `wrapped_top_scan0__scan_clean.pdf` line_items: not found ["('annual maintenance contract for air conditioning units including quarterly inspection visits and replacement of filters', Decimal('1'), Decimal('738.21'), Decimal('738.21'))", "('rice bran oil 5l', Decimal('1'), Decimal('3511.55'), Decimal('3511.55'))"]; extra ["('annual maintenance contract for air conditioning units including quarterly inspection visits and replacement of filters', None, Decimal('738.21'), Decimal('738.21'))", "('rice bran oil 5l', None, Decimal('3511.55'), Decimal('3511.55'))"]
* `wrapped_top_scan0__scan_noise.pdf` line_items: not found ["('corrugated shipping cartons, double wall, printed two colour logo, flat packed, minimum order bundle', Decimal('1'), Decimal('1715.24'), Decimal('1715.24'))", "('network cabling installation per floor, including patch panels, labelling and certification testing', Decimal('1'), Decimal('4648.62'), Decimal('4648.62'))"]; extra ["('corrugated shipping cartons, double wall, printed two colour logo, flat packed, minimum order bundle', None, Decimal('1715.24'), Decimal('1715.24'))", "('network cabling installation per floor, including patch panels, labelling and certification testing', None, Decimal('4648.62'), Decimal('4648.62'))"]
* `wrapped_top_scan0__scan_rotate.pdf` line_items: not found ["('annual maintenance contract for air conditioning units including quarterly inspection visits and replacement of filters', Decimal('3'), Decimal('495.71'), Decimal('1487.13'))", "('usb-c charging cable', Decimal('1'), Decimal('274.76'), Decimal('274.76'))"]; extra ["('annual maintenance contract for air conditioning units including quarterly inspection visits and replacement of filters', None, Decimal('495.71'), Decimal('1487.13'))", "('usb-c charging cable', None, Decimal('274.76'), Decimal('274.76'))"]
* `wrapped_middle_scan0__scan_clean.pdf` line_items: not found ["('network cabling installation per floor, including patch panels, labelling and certification testing', Decimal('10'), Decimal('1380.4'), Decimal('13804.00'))", "('industrial grade stainless steel kitchen preparation table with undershelf and adjustable feet, 180cm', Decimal('12'), Decimal('674.81'), Decimal('8097.72'))"]; extra ["('network cabling installation per floor, including patch panels, labelling and certification testing industrial grade stainless steel kitchen preparation table oe with undershelf and adjustable feet, 180cm huta iics', Decimal('10'), Decimal('1380.40'), Decimal('13804.00'))", "('industrial grade stainless steel kitchen preparation table with undershelf and adjustable feet, 180cm industrial grade stainless steel kitchen preparation table u eft tefen with undershelf and adjustable feet, 180cm', Decimal('10'), Decimal('3046.18'), Decimal('30461.80'))"]
* `wrapped_middle_scan0__scan_rotate.pdf` line_items: not found ["('industrial grade stainless steel kitchen preparation table with undershelf and adjustable feet, 180cm', Decimal('2'), Decimal('495.51'), Decimal('991.02'))"]; extra ["('industrial grade stainless steel kitchen preparation table se with undershelf and adjustable feet, 180cm', Decimal('2'), None, Decimal('991.02'))"]
* `wrapped_middle_scan0__scan_combined.pdf` line_items: not found ["('network cabling installation per floor, including patch panels, labelling and certification testing', Decimal('5.5'), Decimal('2094.34'), Decimal('11518.87'))", "('annual maintenance contract for air conditioning units including quarterly inspection visits and replacement of filters', Decimal('3'), Decimal('2614.3'), Decimal('7842.90'))"]; extra ["('network cabling installation per floor, including patch 5:5 panels, labelling and certification testing', None, Decimal('2094.34'), Decimal('11518.87'))", "('annual maintenance contract for air conditioning units including quarterly inspection visits and replacement of filters', None, Decimal('2614.30'), Decimal('7842.90'))"]
* `extra_cols_scan0__scan_noise.pdf` line_items: not found ["('safety gloves (pair)', Decimal('1'), Decimal('3363.42'), Decimal('3363.42'))", "('rice bran oil 5l model 358', Decimal('25'), Decimal('208.7'), Decimal('5217.50'))"]; extra ["('safety gloves (pair) :', Decimal('1'), Decimal('3363.42'), Decimal('3363.42'))", "('rice bran oil sl model 358 :', Decimal('25'), Decimal('208.70'), Decimal('5217.50'))"]
* `extra_cols_scan0__scan_rotate.pdf` line_items: not found ["('usb-c charging cable model 192', Decimal('4.5'), Decimal('2352.47'), Decimal('10056.81'))", "('thermal paper rolls model 512', Decimal('40'), Decimal('445.84'), Decimal('17833.60'))"]; extra ["('usb-c charging cable model', Decimal('4.5'), Decimal('2352.47'), Decimal('10056.81'))", "('thermal paper rolls model', Decimal('40'), Decimal('445.84'), Decimal('17833.60'))"]
* `extra_cols_scan0__scan_combined.pdf` line_items: not found ["('safety gloves (pair) model 273', Decimal('5'), Decimal('3160.99'), Decimal('13434.21'))"]; extra ["('safety gloves (pair) model 273 o', None, Decimal('3160.99'), Decimal('13434.21'))"]
* `bd_vat_scan0__scan_combined.pdf` line_items: not found ["('copper wire 2.5mm', Decimal('1.5'), Decimal('3842.55'), Decimal('5763.83'))", "('rice bran oil 5l', Decimal('3'), Decimal('114.55'), Decimal('343.65'))"]; extra ["('copper wire 2.5mm', Decimal('5'), Decimal('3842.55'), Decimal('5763.83'))", "('rice bran oil 5l c)', None, Decimal('114.55'), Decimal('343.65'))"]
* `two_col_scan0__scan_clean.pdf` line_items: not found ["('annual maintenance contract for air conditioning units including quarterly inspection visits and replacement of filters', Decimal('1'), Decimal('598.19'), Decimal('598.19'))", "('network cabling installation per floor, including patch panels, labelling and certification testing', Decimal('5'), Decimal('1019.63'), Decimal('5098.15'))"]; extra ["('annual maintenance contract for air conditioning units including quarterly inspection visits and replacement of filters', None, Decimal('598.19'), Decimal('598.19'))", "('network cabling installation per floor, including patch panels, labelling and certification testing', None, Decimal('1019.63'), Decimal('5098.15'))"]
* `two_col_scan0__scan_noise.pdf` currency: predicted 'None', expected 'USD'
* `two_col_scan0__scan_noise.pdf` line_items: not found ["('usb-c charging cable', Decimal('1'), Decimal('3634.16'), Decimal('3634.16'))", "('industrial grade stainless steel kitchen preparation table with undershelf and adjustable feet, 180cm', Decimal('2.5'), Decimal('1323.27'), Decimal('3308.18'))"]; extra ["('usb-c charging cable', Decimal('1'), Decimal('3634.16'), Decimal('363416'))", "('industrial grade stainless steel kitchen preparation table with undershelf and adjustable feet, 180cm', Decimal('2.5'), Decimal('1323.27'), Decimal('330818'))"]
* `two_col_scan0__scan_combined.pdf` line_items: not found ["('annual maintenance contract for air conditioning units including quarterly inspection visits and replacement of filters', Decimal('3'), Decimal('3249.92'), Decimal('9749.76'))", "('industrial grade stainless steel kitchen preparation table with undershelf and adjustable feet, 180cm', Decimal('1.5'), Decimal('2289.75'), Decimal('3434.63'))"]; extra ["('annual maintenance contract for air conditioning units including quarterly inspection visits and replacement of filters', Decimal('2'), Decimal('3249.92'), Decimal('9749.76'))", "('industrial grade stainless steel kitchen preparation table ls with undershelf and adjustable feet, 180cm', None, Decimal('2289.75'), Decimal('3434.63'))"]
