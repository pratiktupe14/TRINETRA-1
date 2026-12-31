# Database Integrity Results (Read-Only Live Verification)

- Canonical SQLite databases verified: **`20 / 20` `ok` (`0` FK violations)**
- Additional research/shadow SQLite databases verified: **`4 / 4` `ok` (`0` FK violations)**
- External services: `postgresql=UNCONFIGURED`, `redis=UNCONFIGURED`, `pgvector=UNCONFIGURED`, `s3=UNCONFIGURED`.

| Tier | Database | Tables | Rows | Journal | FK Issues | Integrity |
| --- | --- | ---: | ---: | --- | ---: | --- |
| `CANONICAL_20` | `trinetra_acwm_v3.sqlite` | 6 | 7640 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_ar_v3.sqlite` | 4 | 56 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_bdr_v3.sqlite` | 7 | 48 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_cho_v3.sqlite` | 6 | 497 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_detection_v3.sqlite` | 10 | 13566 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_udt_v3.sqlite` | 7 | 105 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_endpoint_v3.sqlite` | 15 | 217 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_epr_v3.sqlite` | 7 | 59 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_igv_v3.sqlite` | 7 | 69 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_identity_v3.sqlite` | 19 | 2500 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_incident_v3.sqlite` | 14 | 54 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_kg_v3.sqlite` | 4 | 42972 | `delete` | 0 | **`ok`** |
| `CANONICAL_20` | `de_jobs.sqlite` | 1 | 7 | `delete` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_mlg_v3.sqlite` | 10 | 238 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_network_v3.sqlite` | 16 | 1516 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `de_jobs_v2.sqlite` | 3 | 0 | `delete` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_sci_v3.sqlite` | 7 | 44 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_upi_v3.sqlite` | 4 | 62 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `trinetra_lab_v3.sqlite` | 7 | 92 | `wal` | 0 | **`ok`** |
| `CANONICAL_20` | `cyberheal.db` | 12 | 4224 | `wal` | 0 | **`ok`** |
| `RESEARCH_EXTRA` | `trinetra_anomaly_v3.sqlite` | 8 | 74 | `wal` | 0 | **`ok`** |
| `RESEARCH_EXTRA` | `trinetra_anomaly_v3.sqlite` | 9 | 84 | `wal` | 0 | **`ok`** |
| `RESEARCH_EXTRA` | `trinetra_predictive_99e.sqlite` | 7 | 127 | `wal` | 0 | **`ok`** |
| `RESEARCH_EXTRA` | `shadow_telemetry.db` | 2 | 0 | `wal` | 0 | **`ok`** |
