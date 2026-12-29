# 08 — Alert Deduplication & Idempotency
All-attribute SHA-256 `compute_idempotency_key()` + SQLite `UNIQUE` constraint preserves legitimate same-second distinct events (fixing historical Phase 9.6 6-col bug). Replay run 1 suppressed `1`; replay run 2 suppressed **`10/10`** (`accepted_new=0`).
