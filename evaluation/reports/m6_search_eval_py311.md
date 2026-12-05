# M6 search evaluation (py311, Python 3.11.18)

**Synthetic data only**: 40 invoices in 8 categories, labels written by the same author as the system. These numbers are not an estimate of real-world search quality.

## Keyword search (PostgreSQL full-text, GIN)

18 queries; micro precision **100.0%**, micro recall **100.0%** (TP/FP/FN = [29, 0, 0]). Ground truth uses the engine's own word-prefix semantics, so this verifies indexing/normalisation, not linguistic relevance.
HTTP latency (in-process, 126 requests, 40-invoice DB): median 12.78 ms, p95 17.77 ms, max 26.08 ms.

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

Provider `hashing`, model `hashing-384`, is_semantic=False. Model load 0.0 s. Embedded 40 invoices in 0.011 s (0.287 ms/invoice; 0.157 s wall incl. DB writes). Second pass regenerated: 0 (unchanged 40). Single query embedding median 0.04 ms.

16 queries, 5 relevant invoices each. MRR 0.6375.

| K | Precision@K | Recall@K |
|---|---|---|
| 1 | 0.562 | 0.113 |
| 3 | 0.417 | 0.250 |
| 5 | 0.300 | 0.300 |
| 10 | 0.206 | 0.412 |

Search latency (HTTP in-process, cached query vectors): median 8.6 ms, p95 10.75 ms.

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
| 2000 | common_word | 385 | 23.4 | 29.11 | 31.94 |
| 2000 | two_words | 72 | 52.07 | 56.52 | 60.71 |
| 2000 | invoice_number | 1 | 22.11 | 36.28 | 41.87 |
| 2000 | prefix | 376 | 22.87 | 33.61 | 47.38 |
| 2000 | with_filters | 347 | 27.58 | 35.26 | 128.66 |
| 10000 | common_word | 1983 | 62.57 | 76.08 | 120.35 |
| 10000 | two_words | 363 | 77.59 | 81.13 | 81.65 |
| 10000 | invoice_number | 1 | 56.42 | 60.3 | 65.07 |
| 10000 | prefix | 1988 | 64.28 | 71.19 | 75.86 |
| 10000 | with_filters | 1793 | 67.44 | 70.84 | 77.39 |
