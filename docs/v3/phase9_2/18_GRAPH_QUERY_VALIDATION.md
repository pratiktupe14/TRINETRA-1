# 18 — Bounded Graph Query Validation
- Enforced hard caps: `max_depth <= 2`, `max_nodes <= 80`, `max_edges <= 120`, zero arbitrary SQL/Cypher.
- `CWE-79` neighborhood (`depth=1, nodes<=40, edges<=60`): `40` nodes, `56` edges in **`49.50 ms`**.
- Entity search (`T1059`): cold `41.69 ms`, warm p50 **`36.72 ms`**, warm p95 **`39.95 ms`**.
