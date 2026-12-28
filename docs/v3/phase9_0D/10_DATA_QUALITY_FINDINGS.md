# 10 — Polars Data Quality Audit Findings

| Artifact | Rows | Cols | Total Nulls | Duplicates | Completeness |
|---|---:|---:|---:|---:|---:|
| `openssh_2k.parquet` | 2,000 | 6 | 0 | 0 | 100.00% |
| `openstack_2k.parquet` | 2,000 | 6 | 0 | 0 | 100.00% |
| `linux_2k.parquet` | 2,000 | 6 | 0 | 0 | 100.00% |
| `apache_2k.parquet` | 2,000 | 6 | 0 | 0 | 100.00% |
| `cisa_kev.parquet` | 1,867 | 7 | 0 | 0 | 100.00% |
| `first_epss_sample_5k.parquet` | 5,000 | 7 | 0 | 0 | 100.00% |
| `mitre_d3fend_mappings_sample_5k.parquet` | 5,000 | 5 | 0 | **4,917** | 100.00% |

## Honest Quality Finding (`ti_mitre_d3fend`)
The 5,000-row D3FEND mappings sample shows **4,917 duplicate rows** under the generic first-3-columns projection (`object_id`, `object_type`, `name`). This accurately reflects that many ontology mapping rows share the same leading technique/type/name columns when later predicate/object columns are omitted. A dedicated D3FEND relation-preserving adapter schema is noted for Phase 9.0E+.
