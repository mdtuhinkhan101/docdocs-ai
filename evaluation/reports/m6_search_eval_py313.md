# M6 search evaluation (py313, Python 3.13.18)

**Synthetic data only**: 40 invoices in 8 categories, labels written by the same author as the system. These numbers are not an estimate of real-world search quality.

## Keyword search (PostgreSQL full-text, GIN)

18 queries; micro precision **100.0%**, micro recall **100.0%** (TP/FP/FN = [29, 0, 0]). Ground truth uses the engine's own word-prefix semantics, so this verifies indexing/normalisation, not linguistic relevance.
HTTP latency (in-process, 126 requests, 40-invoice DB): median 12.38 ms, p95 16.53 ms, max 28.91 ms.

| Query | Relevant | Returned | TP | FP | FN |
|---|---|---|---|---|---|
| cement | 3 | 3 | 3 | 0 | 0 |
| notebook | 2 | 2 | 2 | 0 | 0 |
| biryani | 2 | 2 | 2 | 0 | 0 |
| freight | 2 | 2 | 2 | 0 | 0 |
| gloves | 0 | 0 | 0 | 0 | 0 |
| licence | 1 | 1 | 1 | 0 | 0 |
| rent | 1 | 1 | 1 | 0 | 0 |
| Zenith | 2 | 2 | 2 | 0 | 0 |
| INV-2026-007 | 1 | 1 | 1 | 0 | 0 |
| toner | 1 | 1 | 1 | 0 | 0 |
| SSD | 1 | 1 | 1 | 0 | 0 |
| Rotterdam | 2 | 2 | 2 | 0 | 0 |
| steel bars | 1 | 1 | 1 | 0 | 0 |
| cloud hosting | 3 | 3 | 3 | 0 | 0 |
| Zenith Trading | 2 | 2 | 2 | 0 | 0 |
| 2026 014 | 1 | 1 | 1 | 0 | 0 |
| elec | 3 | 3 | 3 | 0 | 0 |
| sanitiser | 1 | 1 | 1 | 0 | 0 |

## Semantic search (all-MiniLM-L6-v2 + pgvector cosine)

**NOT RUN in this environment.** Reason: sentence-transformers is not installed (ModuleNotFoundError: No module named 'sentence_transformers')

No semantic-quality number (Precision@K / Recall@K) or real embedding time is reported because none was measured. Run this script on a machine that has `pip install sentence-transformers` and internet access to download the model once.


### Lexical stand-in baseline (provider `hashing`) - NOT semantic

Hashed word/trigram vectors. Included only to show the pgvector pipeline end to end and to give a lexical reference point; it says nothing about MiniLM quality.

Provider `hashing`, model `hashing-384`, is_semantic=False. Model load 0.0 s. Embedded 40 invoices in 0.01 s (0.259 ms/invoice; 0.104 s wall incl. DB writes). Second pass regenerated: 0 (unchanged 40). Single query embedding median 0.04 ms.

16 queries, 5 relevant invoices each. MRR 0.6375.

| K | Precision@K | Recall@K |
|---|---|---|
| 1 | 0.562 | 0.113 |
| 3 | 0.417 | 0.250 |
| 5 | 0.300 | 0.300 |
| 10 | 0.206 | 0.412 |

Search latency (HTTP in-process, cached query vectors): median 7.41 ms, p95 9.69 ms.

| Query | Expected category | P@5 | R@5 | First relevant rank |
|---|---|---|---|---|
| computer equipment and peripherals | it_hardware | 0.2 | 0.2 | 3 |
| laptops and screens purchase | it_hardware | 0.2 | 0.2 | 1 |
| stationery and paper for the office | office_supplies | 0.2 | 0.2 | 3 |
| printing consumables | office_supplies | 0.0 | 0.0 | None |
| food and drinks for a corporate event | catering | 0.4 | 0.4 | 1 |
| meals for guests | catering | 0.4 | 0.4 | 1 |
| building materials | construction | 0.0 | 0.0 | 10 |
| cement and steel for a construction site | construction | 0.6 | 0.6 | 1 |
| shipping and freight costs | logistics | 0.2 | 0.2 | 3 |
| transport and cargo delivery | logistics | 0.4 | 0.4 | 1 |
| healthcare and medical supplies | medical | 0.0 | 0.0 | 10 |
| protective equipment and medicines | medical | 0.0 | 0.0 | None |
| IT services and software subscriptions | software_services | 0.4 | 0.4 | 1 |
| cloud and web development work | software_services | 0.6 | 0.6 | 1 |
| monthly facility and utility bills | utilities_rent | 0.6 | 0.6 | 1 |
| rent and electricity | utilities_rent | 0.6 | 0.6 | 1 |

## Keyword latency vs database size (in-process HTTP, 15 requests per query)

| Invoices | Query | Matches | Median ms | p95 ms | Max ms |
|---|---|---|---|---|---|
| 2000 | common_word | 385 | 20.15 | 22.69 | 24.87 |
| 2000 | two_words | 72 | 36.03 | 58.43 | 112.01 |
| 2000 | invoice_number | 1 | 18.86 | 23.3 | 23.41 |
| 2000 | prefix | 376 | 20.01 | 20.89 | 21.18 |
| 2000 | with_filters | 347 | 20.05 | 21.96 | 24.2 |
| 10000 | common_word | 1983 | 67.21 | 77.93 | 94.74 |
| 10000 | two_words | 363 | 75.15 | 84.83 | 135.08 |
| 10000 | invoice_number | 1 | 57.3 | 62.78 | 85.66 |
| 10000 | prefix | 1988 | 72.05 | 87.59 | 94.72 |
| 10000 | with_filters | 1793 | 68.7 | 73.59 | 75.88 |
