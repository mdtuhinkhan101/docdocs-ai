# Database

Tables, columns, keys and indexes below are **generated** from a database migrated to the latest Alembic revision (`scripts/dump_schema.py`), so they match the migrations exactly. The design reasoning is in `ARCHITECTURE.md` section 3 and the amendments in section 9.

Changes since the original design (all additive migrations, `0001`-`0007`): per-page extraction columns and `document_pages.layout` (table-aware text, M8), invoice extraction columns, validation / duplicate / cross-check tables, search and job-stage columns, and `invoice_embeddings.chunk_index` (several embeddings per invoice, M8). Milestone 9 added **no** migration (rate-limit counters live in Redis, not PostgreSQL).

Regenerate: `cd backend && DATABASE_URL=postgresql+psycopg://... python ../scripts/dump_schema.py`.

Key behaviours: `documents.sha256` is unique (duplicate uploads); corrections and validation runs are append-only history; deleting a document cascades to its pages, invoices and children; embeddings use pgvector with an HNSW index (`ix_invoice_embeddings_embedding_hnsw`).

Generated from a database at Alembic revision `0007` (PostgreSQL extensions: plpgsql, vector). 12 tables.

```mermaid
erDiagram
  cross_checks ||--o{ cross_check_findings : "cross_check_id"
  invoices ||--o{ cross_check_findings : "left_invoice_id"
  invoices ||--o{ cross_check_findings : "right_invoice_id"
  documents ||--o{ document_pages : "document_id"
  invoices ||--o{ duplicate_candidates : "invoice_a_id"
  invoices ||--o{ duplicate_candidates : "invoice_b_id"
  invoices ||--o{ invoice_embeddings : "invoice_id"
  documents ||--o{ invoices : "document_id"
  invoices ||--o{ line_items : "invoice_id"
  invoices ||--o{ manual_corrections : "invoice_id"
  documents ||--o{ processing_events : "document_id"
  invoices ||--o{ validation_issues : "invoice_id"
  validation_runs ||--o{ validation_issues : "run_id"
  invoices ||--o{ validation_runs : "invoice_id"
```

### `cross_check_findings`

| column | type | null | key / default |
|---|---|---|---|
| id | UUID | no | PK |
| cross_check_id | UUID | no | FK -> cross_checks.id |
| left_invoice_id | UUID | yes | FK -> invoices.id |
| right_invoice_id | UUID | yes | FK -> invoices.id |
| field | VARCHAR(64) | no |  |
| status | VARCHAR(16) | no |  |
| left_value | TEXT | yes |  |
| right_value | TEXT | yes |  |
| left_ref | JSONB | no | default '{}'::jsonb |
| right_ref | JSONB | no | default '{}'::jsonb |
| message | TEXT | yes |  |
| pair_index | INTEGER | yes |  |

Indexes and constraints:
* index `ix_cross_check_findings_check` on (cross_check_id)
* check `ck_cross_check_findings_status_valid`

### `cross_checks`

| column | type | null | key / default |
|---|---|---|---|
| id | UUID | no | PK |
| mode | VARCHAR(16) | no |  |
| document_ids | JSONB | no |  |
| summary | JSONB | no | default '{}'::jsonb |
| created_by | TEXT | yes |  |
| created_at | TIMESTAMP | no | default now() |

Indexes and constraints:
* check `ck_cross_checks_mode_valid`

### `document_pages`

| column | type | null | key / default |
|---|---|---|---|
| id | UUID | no | PK |
| document_id | UUID | no | FK -> documents.id |
| page_number | INTEGER | no |  |
| sheet_name | TEXT | yes |  |
| row_start | INTEGER | yes |  |
| row_end | INTEGER | yes |  |
| method | VARCHAR(24) | no |  |
| content | TEXT | no | default ''::text |
| ocr_confidence | DOUBLE PRECISION | yes |  |
| status | VARCHAR(16) | no | default 'done'::character varying |
| created_at | TIMESTAMP | no | default now() |
| error | TEXT | yes |  |
| duration_ms | INTEGER | yes |  |
| tsv | TSVECTOR | yes |  |
| layout | JSONB | yes |  |

Indexes and constraints:
* index `ix_document_pages_tsv` on (tsv)
* index `uq_document_pages_document_page` on (document_id, page_number) UNIQUE
* unique `uq_document_pages_document_page` (document_id, page_number)

### `documents`

| column | type | null | key / default |
|---|---|---|---|
| id | UUID | no | PK |
| original_name | TEXT | no |  |
| stored_path | TEXT | no |  |
| sha256 | VARCHAR(64) | no |  |
| file_type | VARCHAR(8) | no |  |
| size_bytes | BIGINT | no |  |
| page_count | INTEGER | yes |  |
| pages_done | INTEGER | no | default 0 |
| status | VARCHAR(16) | no | default 'queued'::character varying |
| attempts | INTEGER | no | default 0 |
| error_message | TEXT | yes |  |
| uploaded_by | TEXT | yes |  |
| created_at | TIMESTAMP | no | default now() |
| updated_at | TIMESTAMP | no | default now() |
| processing_stage | VARCHAR(24) | yes |  |

Indexes and constraints:
* index `ix_documents_status_created_at` on (status, created_at)
* index `uq_documents_sha256` on (sha256) UNIQUE
* unique `uq_documents_sha256` (sha256)
* check `ck_documents_file_type_valid`
* check `ck_documents_status_valid`

### `duplicate_candidates`

| column | type | null | key / default |
|---|---|---|---|
| id | UUID | no | PK |
| invoice_a_id | UUID | no | FK -> invoices.id |
| invoice_b_id | UUID | no | FK -> invoices.id |
| score | DOUBLE PRECISION | no |  |
| signals | JSONB | no | default '{}'::jsonb |
| status | VARCHAR(12) | no | default 'candidate'::character varying |
| resolution_note | TEXT | yes |  |
| resolved_by | TEXT | yes |  |
| resolved_at | TIMESTAMP | yes |  |
| created_at | TIMESTAMP | no | default now() |
| updated_at | TIMESTAMP | no | default now() |

Indexes and constraints:
* index `ix_duplicate_candidates_b` on (invoice_b_id)
* index `ix_duplicate_candidates_status` on (status)
* index `uq_duplicate_pair` on (invoice_a_id, invoice_b_id) UNIQUE
* check `ck_duplicate_candidates_ordered_pair`
* check `ck_duplicate_candidates_status_valid`

### `invoice_embeddings`

| column | type | null | key / default |
|---|---|---|---|
| id | UUID | no | PK |
| invoice_id | UUID | no | FK -> invoices.id |
| chunk_text | TEXT | no |  |
| embedding | NULL | no |  |
| model | VARCHAR(128) | no |  |
| text_hash | VARCHAR(64) | no |  |
| created_at | TIMESTAMP | no | default now() |
| chunk_index | INTEGER | no | default 0 |

Indexes and constraints:
* index `ix_invoice_embeddings_embedding_hnsw` on (embedding)
* index `uq_invoice_embeddings_chunk` on (invoice_id, chunk_index) UNIQUE

### `invoices`

| column | type | null | key / default |
|---|---|---|---|
| id | UUID | no | PK |
| document_id | UUID | no | FK -> documents.id |
| is_current | BOOLEAN | no | default true |
| page_start | INTEGER | yes |  |
| page_end | INTEGER | yes |  |
| sheet_name | TEXT | yes |  |
| segment_confidence | DOUBLE PRECISION | yes |  |
| boundary_uncertain | BOOLEAN | no | default false |
| segmentation_signals | JSONB | no | default '{}'::jsonb |
| invoice_number | TEXT | yes |  |
| invoice_date | DATE | yes |  |
| supplier_name | TEXT | yes |  |
| customer_name | TEXT | yes |  |
| subtotal | NUMERIC(18, 4) | yes |  |
| tax | NUMERIC(18, 4) | yes |  |
| total | NUMERIC(18, 4) | yes |  |
| currency | VARCHAR(8) | yes |  |
| field_confidence | JSONB | no | default '{}'::jsonb |
| field_sources | JSONB | no | default '{}'::jsonb |
| extraction_provider | VARCHAR(64) | yes |  |
| review_status | VARCHAR(16) | no | default 'pending'::character varying |
| created_at | TIMESTAMP | no | default now() |
| updated_at | TIMESTAMP | no | default now() |
| original_extraction | JSONB | no | default '{}'::jsonb |
| review_reasons | JSONB | no | default '[]'::jsonb |
| tsv | TSVECTOR | yes |  |

Indexes and constraints:
* index `ix_invoices_document_id` on (document_id)
* index `ix_invoices_norm_number` on (None)
* index `ix_invoices_number_supplier` on (invoice_number, supplier_name)
* index `ix_invoices_review_status` on (review_status)
* index `ix_invoices_total` on (total)
* index `ix_invoices_tsv` on (tsv)
* check `ck_invoices_review_status_valid`

### `line_items`

| column | type | null | key / default |
|---|---|---|---|
| id | UUID | no | PK |
| invoice_id | UUID | no | FK -> invoices.id |
| position | INTEGER | no |  |
| description | TEXT | yes |  |
| quantity | NUMERIC(18, 4) | yes |  |
| unit_price | NUMERIC(18, 4) | yes |  |
| amount | NUMERIC(18, 4) | yes |  |
| source_ref | JSONB | no | default '{}'::jsonb |
| confidence | DOUBLE PRECISION | yes |  |
| tsv | TSVECTOR | yes |  |

Indexes and constraints:
* index `ix_line_items_invoice_position` on (invoice_id, position)
* index `ix_line_items_tsv` on (tsv)

### `manual_corrections`

| column | type | null | key / default |
|---|---|---|---|
| id | UUID | no | PK |
| invoice_id | UUID | no | FK -> invoices.id |
| field_path | VARCHAR(96) | no |  |
| original_value | TEXT | yes |  |
| previous_value | TEXT | yes |  |
| new_value | TEXT | yes |  |
| corrected_by | TEXT | yes |  |
| reason | TEXT | yes |  |
| created_at | TIMESTAMP | no | default now() |

Indexes and constraints:
* index `ix_manual_corrections_invoice_created` on (invoice_id, created_at)

### `processing_events`

| column | type | null | key / default |
|---|---|---|---|
| id | UUID | no | PK |
| document_id | UUID | no | FK -> documents.id |
| stage | VARCHAR(32) | no |  |
| status | VARCHAR(16) | no |  |
| message | TEXT | yes |  |
| duration_ms | INTEGER | yes |  |
| created_at | TIMESTAMP | no | default now() |

Indexes and constraints:
* index `ix_processing_events_document_created` on (document_id, created_at)

### `validation_issues`

| column | type | null | key / default |
|---|---|---|---|
| id | UUID | no | PK |
| run_id | UUID | no | FK -> validation_runs.id |
| invoice_id | UUID | no | FK -> invoices.id |
| rule_code | VARCHAR(48) | no |  |
| severity | VARCHAR(8) | no |  |
| field | VARCHAR(64) | yes |  |
| message | TEXT | no |  |
| details | JSONB | no | default '{}'::jsonb |
| actual | TEXT | yes |  |
| expected | TEXT | yes |  |
| sources | JSONB | no | default '[]'::jsonb |
| resolution_status | VARCHAR(16) | no | default 'open'::character varying |
| resolution_note | TEXT | yes |  |
| resolved_by | TEXT | yes |  |
| resolved_at | TIMESTAMP | yes |  |

Indexes and constraints:
* index `ix_validation_issues_invoice` on (invoice_id)
* index `ix_validation_issues_run` on (run_id)
* check `ck_validation_issues_resolution_status_valid`
* check `ck_validation_issues_severity_valid`

### `validation_runs`

| column | type | null | key / default |
|---|---|---|---|
| id | UUID | no | PK |
| invoice_id | UUID | no | FK -> invoices.id |
| trigger | VARCHAR(24) | no |  |
| passed | BOOLEAN | no |  |
| error_count | INTEGER | no | default 0 |
| warning_count | INTEGER | no | default 0 |
| created_at | TIMESTAMP | no | default now() |

Indexes and constraints:
* index `ix_validation_runs_invoice_created` on (invoice_id, created_at)

