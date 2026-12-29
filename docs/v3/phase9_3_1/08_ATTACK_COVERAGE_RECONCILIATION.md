# MITRE ATT&CK Coverage Mathematical Reconciliation

## Exact Resolution of `389 + 248 - 207 = 430` vs `422`

- **SigmaHQ declared (all incl. deprecated):** `389`
- **Elastic TOML declared (quarantined):** `248`
- **Cross-source overlap:** `207`
- **Raw declared union:** **`430`**
- **Excluded non-active Enterprise IDs (all `REVOKED` in KG `kgs_cbc15565d2`):** **`8`**
  - `T1070.001, T1070.002, T1086, T1562, T1562.001, T1562.002, T1562.004, T1562.006`
- **Active Enterprise matched:** **`422 / 706`**

## All 8 Audited Denominators

| Level | Unique Declared | Active KG Matched | Denominator | Coverage % |
| --- | ---: | ---: | ---: | ---: |
| `1_source_declared_all_incl_quarantined` | 430 | 422 | 706 | 59.77% |
| `2_trusted_source_active_sigma_only` | 380 | 380 | 706 | 53.82% |
| `3_parsed_rule_coverage_sigma` | 389 | 385 | 706 | 54.53% |
| `4_supported_rule_coverage_sigma_boolean_subset` | 369 | 369 | 706 | 52.27% |
| `5_event_schema_compatible_coverage_sigma` | 256 | 256 | 706 | 36.26% |
| `6_fixture_validated_coverage` | 3 | 3 | 706 | 0.42% |
| `7_replay_validated_coverage` | 3 | 3 | 706 | 0.42% |
| `8_operationally_validated_coverage` | 0 | 0 | 706 | 0.0% |
