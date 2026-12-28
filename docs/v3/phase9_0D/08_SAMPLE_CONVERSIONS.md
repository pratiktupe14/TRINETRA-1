# 08 — Representative Sample Conversions Summary

7 representative conversions were executed on **2026-12-28T18:37:24Z** (`compression=zstd`, `row_group_size=5000`), producing **`19,867` rows** and **`218,614` bytes** of Parquet output.

| Adapter | Sample Scope | Rows | Source Bytes | Parquet Bytes | Ratio* | Rows/sec |
|---|---|---:|---:|---:|---:|---:|
| `sys_loghub_openssh` | FULL_2K_LOG_SAMPLE | 2,000 | 225,216 | 30,033 | 7.50× | 15,260.3 |
| `sys_loghub_openstack` | FULL_2K_LOG_SAMPLE | 2,000 | 595,119 | 60,030 | 9.91× | 42,338.7 |
| `sys_loghub_linux` | FULL_2K_LOG_SAMPLE | 2,000 | 216,485 | 28,833 | 7.51× | 41,706.5 |
| `sys_loghub_apache` | FULL_2K_LOG_SAMPLE | 2,000 | 171,239 | 24,561 | 6.97× | 49,098.8 |
| `vuln_cisa_kev` | FULL_CSV_CONVERSION | 1,867 | 1,229,542 | 29,696 | 41.40× | 31,154.0 |
| `vuln_first_epss` | BOUNDED_SAMPLE_5000_ROWS | 5,000 | 3,046,799 | 41,620 | *73.21×* | 82,472.5 |
| `ti_mitre_d3fend` | BOUNDED_SAMPLE_5000_ROWS | 5,000 | 7,340,440 | 3,841 | *1,911.08×* | 74,363.9 |

*Important Caveat:* For `BOUNDED_SAMPLE_5000_ROWS` (`vuln_first_epss`, `ti_mitre_d3fend`), `source_bytes` is the **full raw archive/CSV size** while `output_bytes` contains only **5,000 sampled rows**. Do not interpret those two ratios as full-dataset compression ratios.
