# Phase 9.15.1 Reconciliation Audit

- Total EP scenarios: **50**
- Mutually exclusive sum by `evidence_class`: **50**

| Evidence Class | Count |
| --- | --- |
| `CONTROLLED_FIXTURE` | 13 |
| `POLICY_REJECTION` | 16 |
| `READ_ONLY` | 10 |
| `SIMULATED` | 9 |
| `UNCONFIGURED` | 1 |
| `UNSUPPORTED_PLATFORM` | 1 |

## Key Clarifications
- `EP22` & `EP24` are the 2 `CONTROLLED_FIXTURE` quarantine/restore cases (strictly disjoint from the 16 `POLICY_REJECTION` and 9 `SIMULATED` rows).
- Real Microsoft Defender active telemetry was NOT elevated/queried; availability is honestly distinguished from observed evidence.
- `jsonschema` remains uninstalled (no unsolicited installs); CycloneDX/SPDX exports remain honestly labeled **structural validation**.
