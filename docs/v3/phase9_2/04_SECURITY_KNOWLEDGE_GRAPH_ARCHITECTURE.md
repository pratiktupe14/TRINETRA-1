# 04 — Security Knowledge Graph Architecture
Package: `src/shield_rca/v3/knowledge_graph/` (`5` modules): `__init__.py`, `models.py`, `repository.py`, `builder.py`, `service.py`.
- Lightweight SQLite indexed graph (`trinetra_kg_v3.sqlite`, `25,018,368 B`, zero Neo4j/Redis required).
- Active snapshot: **`10,401` entities**, **`32,569` unique relationships**, **`0` dangling internal references**, **`1,687` legitimate external references**.
- See [35_security_knowledge_graph.svg](../diagrams/35_security_knowledge_graph.svg).
