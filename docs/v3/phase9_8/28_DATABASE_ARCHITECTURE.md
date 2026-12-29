# 28 — Database Architecture
Isolated SQLite WAL database `D:\TRINETRA\dataset\12_processed\incident_intelligence\trinetra_incident_v3.sqlite` with normalized tables, `PRAGMA foreign_keys=ON`, `UNIQUE idempotency_key`, and indexed `(source_namespace, observed_at_num)` queries. Legacy `cyberheal.db` untouched.
