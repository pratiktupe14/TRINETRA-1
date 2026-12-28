# 04 — Schema Registry & Legacy Isolation

`src/shield_rca/v3/data_engineering/schemas.py` registers **7 schemas** (`SCHEMA_VERSION = "3.0.0"`):

| Schema ID | Domain | Compatible with v3 Parquet | Notes |
|---|---|---|---|
| `v1_domain_a_280d` | `DOMAIN_A_LEGACY` | **False** | Frozen production `StateResidualDynamicsModel` zero-IP representation (`150+48+66+6+10`) |
| `v1_domain_b_ctu13` | `DOMAIN_B_LEGACY` | **False** | Isolated native Argus CTU-13 representation (`world_model_280d_compatible=False`) |
| `v3_network_flow` | `NETWORK_SECURITY` | True | Standardized flow record (9 columns) |
| `v3_identity_event` | `IDENTITY_SECURITY` | True | Authentication/process/DNS event (9 columns) |
| `v3_system_log` | `SYSTEM_INTELLIGENCE` | True | Parsed log record (6 columns) |
| `v3_vuln_advisory` | `VULNERABILITY_INTELLIGENCE` | True | Knowledge-base advisory record (7 columns, NOT supervised training) |
| `v3_threat_knowledge` | `THREAT_INTELLIGENCE` | True | Knowledge-base ontology/mapping record (5 columns, NOT supervised training) |

No legacy 280-D or 65-D feature arrays were altered or mixed with v3 Parquet schemas.
