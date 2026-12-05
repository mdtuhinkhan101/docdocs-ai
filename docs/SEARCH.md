# Search (Milestone 6)

Two independent search modes over **current** invoices (an invoice replaced by a re-extraction is not searched).
Keyword search never imports the embedding code, so it keeps working when the embedding model, PyTorch or pgvector is missing.

## Keyword search - `GET /api/v1/search/keyword`
PostgreSQL full-text search with GIN indexes:

| Source | Column | Index |
|---|---|---|
| invoice number (weight A), supplier + customer (weight B) | `invoices.tsv` (generated) | `ix_invoices_tsv` |
| line-item descriptions | `line_items.tsv` (generated) | `ix_line_items_tsv` |
| extracted document text of the pages the invoice sits on | `document_pages.tsv` (generated) | `ix_document_pages_tsv` |

* The columns are `GENERATED ... STORED`, so the index can never be out of date: a manual correction is searchable immediately.
* Text config `simple` (no stemming, no stop words, language-neutral). ASCII punctuation becomes a space, so `INV-2026-001`, `inv 2026 001` and `INV/2026/001` find each other. Non-ASCII text (Bangla, accented letters) is left to PostgreSQL's parser; Bangla words with conjuncts/vowel signs were tested end to end.
* **All query words must be found** (as word prefixes: `elec` finds `electricity`), each one anywhere in the invoice (number, supplier/customer, a line item, or its page text). At most `SEARCH_MAX_TERMS` (8) words, 200 characters.
* Execution: for every word, the ids from the three GIN-indexed sources are united; the per-word sets are intersected; filters and ranking run only on that set.
* Ranking: `ts_rank_cd` of the header (+ 0.5 x best line item + 0.25 x best page) + 1.0 for an exact invoice-number match. Ties: newest invoice date.
* Each hit says where it matched (`invoice_fields`, `line_items`, `document_text`) and, for document text, a snippet with the matching words in `[[ ]]`.
* Filters: `date_from`, `date_to`, `min_amount`, `max_amount`, `currency`, `file_type`, `status` (document processing status), `review_status`. Amount filters compare the invoice total as stored and do not convert currencies. Pagination: `page`, `page_size` (max 100).
* Invalid input (empty query, too many words, bad date/currency/enum, `date_from` after `date_to`) returns 422. Words are bound parameters, and only letters/digits ever reach `to_tsquery`.

## Semantic search - `GET /api/v1/search/semantic`
* Model: `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions, normalised), run locally. Vectors live in `invoice_embeddings.embedding` (pgvector, HNSW index with `vector_cosine_ops`); score = cosine similarity `1 - (embedding <=> query)`. `min_score` optionally cuts weak hits. Same filters and pagination as keyword search.
* Each invoice is embedded as several chunks (see "Chunked embeddings" below): number, supplier, customer, date, total + currency, line-item descriptions and a short excerpt of the page text.
* **No needless regeneration:** each row stores `text_hash = sha256(model + text)`. Embeddings are only (re)computed when the invoice text or the model changed. The pipeline embeds new invoices automatically (stage `indexing`, event `embedding`), a manual correction re-embeds only that invoice if its text changed, and `POST /search/semantic/reindex` fills gaps (`limit`, `force`). Embeddings of replaced invoices are deleted by reindex.
* Query vectors are cached (small LRU), so repeating a query does not run the model again.
* **Availability:** `GET /search/status` reports `available`, `provider`, `model`, `is_semantic`, `reason`, and how many invoices are indexed. If PyTorch/sentence-transformers is not installed, the model cannot be loaded (e.g. no internet and no local copy), pgvector is missing, or `EMBEDDING_PROVIDER=none`, `/search/semantic` and `/search/semantic/reindex` return **503 with the reason**; everything else, including keyword search and document processing, is unaffected. A failed model load is not retried for `SEMANTIC_RETRY_SECONDS`.
* `EMBEDDING_PROVIDER=hashing` is a deterministic lexical stand-in (hashed words and trigrams). It is **not semantic**, is reported with `is_semantic=false`, and exists only so the pgvector pipeline can be tested without model weights.

## Chunked embeddings (Milestone 8)
MiniLM reads at most 256 word pieces (about 1,000 characters) and silently ignores the rest, so M6's single text per invoice hid every line item after the first few.
An invoice is now split into chunks (`app/services/search/text.py`): header facts + first items, further item chunks that repeat "Invoice X from Y" for context, and a short document excerpt
(700 characters per chunk, at most 8 chunks; `EMBEDDING_CHUNK_CHARS`, `EMBEDDING_MAX_CHUNKS`, `EMBEDDING_EXCERPT_CHARS`). Table `invoice_embeddings` has one row per (invoice, `chunk_index`); migration 0007.
Semantic search ranks an invoice by its **best chunk**.

## Hybrid search - `GET /api/v1/search/hybrid`
Reciprocal rank fusion of two rankings: keyword (invoices containing ANY query word, so a paraphrase sharing one word still contributes) and semantic. Score = sum of 1/(60 + rank) over the legs (depth 100 each).
Every hit says which leg found it (`matched_by`, `keyword_rank`, `semantic_rank`). If semantic search is unavailable the endpoint still answers (HTTP 200, `semantic_used=false`, keyword leg only).
Keyword search stays independent of the embedding model.

Performance note (measured, 1,000-page benchmark with 795 invoices): hybrid took about 1.1 s because PostgreSQL's JIT compiler spent about 0.5 s compiling the query. The application's database connections now set `jit=off`.

## Installing the model (optional)
```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu     # CPU build, much smaller than the default
pip install -r backend/requirements-semantic.txt
# first use downloads ~90 MB from huggingface.co and caches it; afterwards EMBEDDING_LOCAL_FILES_ONLY=true works offline
curl -X POST -H "X-API-Key: $API_KEY" "localhost:8000/api/v1/search/semantic/reindex"
curl -H "X-API-Key: $API_KEY" "localhost:8000/api/v1/search/status"
```

## Verifying the real model on your machine (`evaluation/semantic/verify_semantic.py`)
The real model could not be installed where this project was built, so **no real semantic-search result is claimed**. Run this once on Windows/WSL2 (or any machine that can reach huggingface.co) and send back the printed block:
```bash
cd backend && . .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu      # CPU build, much smaller than the default
pip install -r requirements-semantic.txt
python ../evaluation/semantic/verify_semantic.py
```
It refuses to run on a stand-in (no hashing fallback; if the model cannot load it prints NOT MEASURED and exits 2), checks that the vectors are 384-dimensional unit vectors and that synonyms are closer than unrelated text, then compares BM25 keyword, semantic and hybrid rankings on 36 invoices and 36 queries: 24 paraphrase queries that share no content word with their answer (the script verifies this and refuses to run otherwise) and 12 exact-term controls. It also reports model load time, indexing speed, query latency and peak memory, with versions and a weights checksum, in `evaluation/reports/semantic_verification_<time>.{json,md}`. Exit codes: 0 measured and all checks passed, 1 measured with a failed check, 2 not measured.

What the dataset can and cannot say: 36 hand-written invoices test whether the model connects meaning at all, not performance on real invoices. The keyword baseline is BM25 with any-word matching, stronger than the app's strict keyword search.

## Verification status
See `evaluation/reports/m6_search_eval_*.md`. In the environment this project was built and tested in, `sentence-transformers` is not installed and huggingface.co is not reachable, so **the real MiniLM model was never executed**: semantic relevance (Precision@K/Recall@K) and real embedding speed are unmeasured. What was verified: the pgvector storage/cosine/HNSW pipeline, pagination, filters, hash-based skipping, cache, 503 behaviour (with a lexical stand-in), and the wrapper code against a stand-in model class.

## Limits
* Keyword search has no stemming/synonyms/typo tolerance (`rent` does not find `rented`; prefix matching only helps for word beginnings).
* Keyword latency grows with the database; measured numbers are in the evaluation report (about 55-70 ms at 10,000 synthetic invoices on the build machine).
* HNSW with strict filters can return fewer than `page_size` rows on large databases (a pgvector property); at small scale pgvector scans exactly.
* Up to 8 chunks per invoice (a 40-item invoice may not be fully covered); no document-level retrieval; hybrid uses fixed RRF without tuning.
* Changing `EMBEDDING_MODEL` to a model with a different dimension needs a schema change (the column is `vector(384)`).
