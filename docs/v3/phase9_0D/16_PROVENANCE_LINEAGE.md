# 16 — Provenance & SHA-256 Lineage

Every processed Parquet artifact records its exact source and output SHA-256 in `<DATASET_ROOT>/12_processed/manifests/processed_manifest.json`:

| Adapter | Source SHA-256 (prefix) | Output SHA-256 (prefix) | Processed UTC |
|---|---|---|---|
| `sys_loghub_openssh` | `1e4912727fa8` | `2c87b8904073` | 2026-12-28T18:37:22Z |
| `sys_loghub_openstack` | `025a1bc64ff5` | `edeedc6cac12` | 2026-12-28T18:37:23Z |
| `sys_loghub_linux` | `b3e20bc1afe7` | `06d336f12094` | 2026-12-28T18:37:23Z |
| `sys_loghub_apache` | `c7efa3eb686e` | `a497af50f40f` | 2026-12-28T18:37:23Z |
| `vuln_cisa_kev` | `281918204dbb` | `02f225b87bf7` | 2026-12-28T18:37:24Z |
| `vuln_first_epss` (5k) | `06e74d3ec432` | `c16042e25e61` | 2026-12-28T18:37:24Z |
| `ti_mitre_d3fend` (5k) | `6c345bbef3f5` | `44d221ded2f0` | 2026-12-28T18:37:24Z |

Schema version `3.0.0`, processing version `9.0D`.
