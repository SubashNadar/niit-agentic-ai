# Data Model: ResearchHub MVP

Source of truth for field-level shape is `docs/requirements/sample_database_schema.sql`
(six real tables + seed data) plus the additions below required by STRATEGY.md. SQLAlchemy
models live in `src/backend/app/db/models/`; Alembic migrations that create these tables
are `0001_initial_schema.py`, `0002_pgvector_chunks.py`, `0003_query_logs_escalations.py`.

## Entities mirrored from `sample_database_schema.sql`

### Paper
| Field | Type | Notes |
|---|---|---|
| paper_id | serial PK | |
| title | varchar(500) not null | |
| abstract | text | |
| publication_year | integer | |
| publication_venue | varchar(200) | |
| doi | varchar(100) unique | nullable — preprints may lack one |
| arxiv_id | varchar(50) | |
| citation_count | integer default 0 | |
| pdf_path | varchar(500) | |
| is_latest_version | boolean default true | **addition**, not in sample SQL — STRATEGY §1 versioning: re-ingesting a newer arXiv version keeps old vectors queryable but flips this to false on the superseded row |
| created_at / updated_at | timestamp | |

### Author
| Field | Type |
|---|---|
| author_id | serial PK |
| name | varchar(200) not null |
| affiliation | varchar(300) |
| email | varchar(200) |
| orcid | varchar(50) |
| h_index | integer |
| created_at | timestamp |

### PaperAuthor (join)
`(paper_id, author_id)` composite PK, `author_position` integer, `is_corresponding`
boolean default false. Cascade delete from both parents.

### Keyword
`keyword_id` serial PK, `keyword` varchar(100) not null unique, `category` varchar(100).

### PaperKeyword (join)
`(paper_id, keyword_id)` composite PK. Cascade delete from both parents.

### Citation
`(citing_paper_id, cited_paper_id)` composite PK, `citation_context` text nullable.
Both FKs cascade delete.

## New entities (not in sample SQL)

### Chunk
The retrievable unit for hybrid search. MVP only populates `node_type=ABSTRACT` rows (one
per seeded paper, via `scripts/seed_dev_data.py`); `TEXT`/`TABLE`/`FIGURE` rows are the
Phase-2 ingestion path (`app/services/ingestion/`).

| Field | Type | Notes |
|---|---|---|
| chunk_id | UUID PK | |
| paper_id | FK → papers, not null, cascade delete | |
| node_type | enum(ABSTRACT, TEXT, TABLE, FIGURE) | |
| parent_chunk_id | nullable self-FK → chunks | supports the Phase-2 hierarchical parent/child retrieval pattern (STRATEGY §2); always null for MVP's flat abstract chunks |
| section_title | varchar(300) nullable | |
| section_type | enum(abstract, intro, method, result, discussion, conclusion) nullable | |
| page_start / page_end | integer nullable | |
| content | text not null | |
| cited_ref_ids | JSONB default `[]` | ref IDs cited within this chunk, for citation-aware retrieval (STRATEGY §2) |
| embedding | `vector(1536)` | OpenAI `text-embedding-3-small` dimension for MVP. **Locked-in future migration cost**: Phase-2 SPECTER2 embeddings are 768-dim — switching requires a new migration (new column or table) plus a full re-embed job, not a config flag. Documented now so it isn't a surprise later. |
| content_tsv | computed tsvector (generated column from `content`) | backs the sparse half of hybrid retrieval |
| is_latest_version | boolean default true | mirrors the parent paper's flag for filter pushdown without a join |

Indexes: HNSW on `embedding` (cosine ops), GIN on `content_tsv`.

### QueryLog
One row per routing decision, per STRATEGY §4 Stage 4 (drift monitoring / future eval
harness input).

| Field | Type |
|---|---|
| query_log_id | UUID PK |
| query_text | text not null |
| route | enum(RAG, SQL, HYBRID, CLARIFY) |
| confidence | float |
| entities | JSONB |
| latency_ms | integer |
| created_at | timestamp default now |

### Escalation
Per STRATEGY §7 handoff packet.

| Field | Type |
|---|---|
| escalation_id | UUID PK |
| status | enum(pending, in_review, resolved) default pending |
| conversation | JSONB |
| final_answer_attempt | text |
| retrieved_sources | JSONB |
| failed_guardrails | JSONB (list of strings) |
| routing_trace | JSONB |
| suggested_reviewer_expertise | JSONB (list of strings) |
| created_at / resolved_at | timestamp |

## Relationships

```
Paper 1──* PaperAuthor *──1 Author
Paper 1──* PaperKeyword *──1 Keyword
Paper 1──* Citation(citing) ; Paper 1──* Citation(cited)     [self-referential via Paper]
Paper 1──* Chunk
Chunk *──1 Chunk (parent_chunk_id, nullable, Phase-2 only)
```
`QueryLog` and `Escalation` are standalone — they reference paper/chunk IDs inside JSONB
payloads (routing_trace, retrieved_sources) rather than FKs, since a handoff packet is a
point-in-time snapshot that must survive the referenced rows changing later.

## Response contracts (mirrored, not duplicated, in `app/schemas/`)

`POST /api/v1/query` → `{answer, citations: [{claim, node_id, paper_id, status}],
confidence, route_used, sources: [{paper_id, title, score}]}`

`GET /api/v1/papers` → `{items: [{paper_id, title, abstract, publication_year,
publication_venue, doi, arxiv_id, citation_count, authors: [{name, affiliation}],
keywords: [str]}], total, page, page_size}`

SSE contract (`app/services/streaming/events.py`) — see `docs/architecture/STRATEGY.md`
§6 for the full event sequence; field names there are the single source of truth and are
enforced by `tests/backend/test_sse_events_contract.py`.
