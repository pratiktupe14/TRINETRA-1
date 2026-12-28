# 09 — Empirical Performance Benchmarks

All measurements recorded from real execution on the development laptop (CPU/RAM bounded, `memory_limit=256MB`, `threads=2` for DuckDB):

| Adapter | Write Duration (ms) | Rows/sec | RSS Before → After (MB) | RSS Delta (MB) | DuckDB Cold (ms) | DuckDB Warm (ms) |
|---|---:|---:|---:|---:|---:|---:|
| `sys_loghub_openssh` | 80.266 | 15,260.3 | 374.91 → 379.55 | +4.63 | 301.029 | 63.261 |
| `sys_loghub_openstack` | 11.502 | 42,338.7 | 419.43 → 422.06 | +2.63 | 55.221 | 54.714 |
| `sys_loghub_linux` | 8.027 | 41,706.5 | 425.08 → 425.43 | +0.35 | 51.562 | 55.398 |
| `sys_loghub_apache` | 7.597 | 49,098.8 | 427.57 → 427.76 | +0.19 | 49.272 | 50.494 |
| `vuln_cisa_kev` | 11.389 | 31,154.0 | 430.81 → 431.04 | +0.23 | 68.668 | 56.298 |
| `vuln_first_epss` (5k) | 12.718 | 82,472.5 | 433.43 → 433.96 | +0.54 | 68.440 | 51.777 |
| `ti_mitre_d3fend` (5k) | 11.070 | 74,363.9 | 445.18 → 445.21 | +0.04 | 60.128 | 57.532 |

First DuckDB query incurred engine initialization (`301.029 ms` on `openssh_2k.parquet`); subsequent queries stabilized between `49.272 ms` and `68.668 ms`.
