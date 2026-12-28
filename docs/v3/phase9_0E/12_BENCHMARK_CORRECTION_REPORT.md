# 12 — Corrected Equivalent-Scope Benchmark Report

## Phase 9.0D Reconciliation (Corrected Sample Caveats)
| Source Dataset | Phase 9.0D Ratio | Scope | Eq-Scope Valid? | Correction Note |
|---|---:|---|---|---|
| `sys_loghub_openssh` | 7.499× | FULL_DATASET | Yes | Full 2k file converted end-to-end |
| `sys_loghub_openstack` | 9.914× | FULL_DATASET | Yes | Full 2k file converted end-to-end |
| `sys_loghub_linux` | 7.508× | FULL_DATASET | Yes | Full 2k file converted end-to-end |
| `sys_loghub_apache` | 6.972× | FULL_DATASET | Yes | Full 2k file converted end-to-end |
| `vuln_cisa_kev` | 41.404× | FULL_DATASET | Yes | Full CSV converted end-to-end |
| `vuln_first_epss` | 73.205× | BOUNDED_SAMPLE | **No** | Replaced by **`2.006×`** (decompressed bytes consumed vs 5k Parquet) |
| `ti_mitre_d3fend` | 1,911.075× | BOUNDED_SAMPLE | **No** | Replaced by **`23.159×`** (full 26-col + catalog vs 44,544 normalized rows) |

## Phase 9.0E Measured Equivalent-Scope Benchmarks (`11` Datasets, `83,317` Rows, `1,377,826` B)
| Dataset | Scope | Bytes Consumed | Parquet B | Eq Ratio | Rows/s | DuckDB C/W (ms) |
|---|---|---:|---:|---:|---:|---:|
| `ti_mitre_d3fend_v3_1` | FULL_DATASET | 7,365,818 | 318,055 | 23.159× | 142,578.3 | 240.7 / 45.0 |
| `ti_mitre_attack_ics_mobile_v3_1` | FULL_DATASET | 11,437,858 | 292,411 | 39.116× | 45,185.6 | 43.5 / 36.6 |
| `vuln_mitre_cwe_v3_1` | FULL_DATASET | 19,201,307 | 96,825 | 198.309× | 4,053.0 | 42.9 / 39.0 |
| `ti_mitre_capec_v3_1` | FULL_DATASET | 3,849,998 | 119,306 | 32.270× | 26,220.9 | 31.7 / 41.1 |
| `vuln_nvd_2003_v3_1` | FULL_DATASET | 7,914,241 | 46,264 | 171.067× | 29,321.8 | 36.7 / 33.6 |
| `vuln_osv_pypi_sample_500` | BOUNDED_SAMPLE | 2,466,977 | 63,137 | 39.073× | 7,194.9 | 36.0 / 33.6 |
| `vuln_osv_npm_sample_500` | BOUNDED_SAMPLE | 1,608,984 | 59,357 | 27.107× | 750.8 | 38.6 / 32.5 |
| `vuln_cisa_kev_v3_1` | FULL_DATASET | 1,229,542 | 106,311 | 11.566× | 68,546.5 | 34.6 / 36.3 |
| `vuln_first_epss_sample_5k_v3_1` | BOUNDED_SAMPLE | 148,996 | 74,270 | 2.006× | 266,263.4 | 37.4 / 32.3 |
| `vuln_cisa_vulnrichment_500` | BOUNDED_SAMPLE | 4,971,260 | 10,268 | 484.151× | 265.3 | 35.0 / 40.0 |
| `vuln_vexhub_sample_100` | BOUNDED_SAMPLE | 9,067,869 | 191,622 | 47.322× | 107,545.2 | 39.9 / 36.8 |
