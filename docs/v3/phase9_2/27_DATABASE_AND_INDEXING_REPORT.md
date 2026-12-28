# 27 — Database & Indexing Report
Separate writable SQLite Knowledge Graph DB (`<DATASET_ROOT>/12_processed/knowledge_graph/trinetra_kg_v3.sqlite`, `25,018,368 B`) with indexes on `entity_type`, `source_id`, `display_name`, `source_entity_id`, `target_entity_id`, `relationship_type`.
- Strictly refuses `cyberheal.db` (`V3ProtectedPathError`).
- Explicit Windows-safe connection closing (`try/finally: con.close()`).
- Optional PostgreSQL remains unconfigured/not installed.
