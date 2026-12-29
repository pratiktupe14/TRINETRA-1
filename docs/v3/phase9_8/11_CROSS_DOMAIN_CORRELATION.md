# 11 — Cross-Domain Correlation Engine
Indexed non-quadratic `(source_namespace, entity_ref)` buckets emit `CORRELATED`, `POSSIBLY_RELATED`, `INDEPENDENT`, `CONFLICTING_EVIDENCE`, `INSUFFICIENT_EVIDENCE`, `OUTSIDE_TIME_WINDOW`, and `INCOMPATIBLE_NAMESPACE`, blocking derived-event double-counting. Controlled fixture F1 = **`0.8`** (`TP=6, FP=3, FN=0`).
