# Timing Difference Reconciliation (`443.81 ms` vs `11.872 ms`)

- Sum of 30 per-scenario `duration_ms`: `30 × 11.872 ms = 356.16 ms`.
- Remaining **`87.65 ms`** (`443.81 - 356.16`) is one-time pipeline overhead: SQLite WAL initialization, schema creation, batch inserts (`agents`, `workflows`, `messages`, `learning`, `audit_log`), and JSON manifest serialization (`total_duration_ms = 443.81` ms).
