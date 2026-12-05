# Pipeline benchmark (m8): 1000 pages, 795 invoices (synthetic, digital)

Document status **needs_review**; failures: none; page errors: None.

## Time and memory

* processing 39.33 s for 1000 pages = 0.0393 s/page (25.4 pages/s); upload 0.21 s
* stage seconds (from processing events): {'text_extraction': 16.14, 'segmentation': 0.44, 'invoice_extraction': 11.82, 'validation': 8.53, 'pipeline': 39.32}
* peak memory 435.3 MB (after importing the app: 223.9 MB)

## Extraction against ground truth

* extracted 795 invoices for 795 generated; matched by number 795; extra 0
* field accuracy 100.0% on matched; invoices with every field exact 100.0%; page ranges exact 100.0%
* flagged for review: 94

## Database

* row counts {'documents': 1, 'document_pages': 1000, 'invoices': 795, 'line_items': 10356, 'validation_runs': 795, 'validation_issues': 1638, 'duplicate_candidates': 0, 'invoice_embeddings': 2232, 'processing_events': 8}; database 40.5 MB, of which page layout JSON 1.5 MB

| Query | median ms | p95 ms | runs |
|---|---|---|---|
| list invoices (page 1, 25) | 19.1 | 20.0 | 15 |
| list invoices filtered by supplier | 21.0 | 22.0 | 15 |
| invoice detail with line items | 6.5 | 7.1 | 15 |
| keyword search (all words) | 187.1 | 231.7 | 15 |
| semantic search (hashing stand-in) | 20.6 | 24.1 | 15 |
| hybrid search (hashing stand-in) | 212.6 | 395.8 | 15 |
| document page text | 12.2 | 13.7 | 10 |

Indexing: 7.54 s (hashing provider: times the chunking + DB writes, says nothing about semantic quality).
Result: {'created': 795, 'updated': 0, 'unchanged': 0, 'removed_stale': 0, 'embedding_seconds': 0.727, 'chunks_embedded': 2232, 'remaining': 0}

Synthetic digital PDF; scans/OCR not included. Single run on one machine.
