# 02 — Phase 9.8 Correlation Defect Fix
- Fixed `correlation_engine.py`: added `_is_compatible_cross_domain()` preventing `DERIVED DETECTION ↔ IDENTITY` false edges, and broadened `CONFLICTING_EVIDENCE` to catch `MEDIUM` `PREDICTED` AI scores vs `HEALTHY` reports.
- Before: `{'tp': 6, 'fp': 3, 'fn': 0, 'precision': 0.6667, 'recall': 1.0, 'f1': 0.8}`
- After: **`{'tp': 6, 'fp': 0, 'fn': 0, 'precision': 1.0, 'recall': 1.0, 'f1': 1.0}`** (controlled fixture; `conflicting_edges=3`, `possibly_related_edges=3`).
