# Phase 9.16.1 Reconciliation Audit

- Total IG scenarios: **60**
- Mutually exclusive sum by `evidence_class`: **60**

| Evidence Class | Count |
| --- | --- |
| `CONTROLLED_FIXTURE` | 11 |
| `POLICY_REJECTION` | 19 |
| `READ_ONLY` | 21 |
| `SIMULATED` | 6 |
| `UNCONFIGURED` | 2 |
| `UNSUPPORTED_PLATFORM` | 1 |

## Key Clarifications
- Synthetic identities use namespace-scoped pseudonyms and never become operational TRINETRA app users.
- Phase 9.13 identity fixture recovery verified before/after SHA-256 bit-identical.
- `jsonschema` remains uninstalled (optional dependency; SBOM validation stays honestly labeled **structural validation**).
