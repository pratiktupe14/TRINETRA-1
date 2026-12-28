# 07 — Parquet Storage Layout & Exclusions

Processed Parquet outputs live exclusively under `<DATASET_ROOT>/12_processed/` (outside the Git repository):
- `parquet/system_intelligence/`: `openssh_2k.parquet`, `openstack_2k.parquet`, `linux_2k.parquet`, `apache_2k.parquet`
- `parquet/vulnerability_intelligence/`: `cisa_kev.parquet`, `first_epss_sample_5k.parquet`
- `parquet/threat_intelligence/`: `mitre_d3fend_mappings_sample_5k.parquet`
- `manifests/`: `processed_manifest.json`, `de_jobs.sqlite`

All raw datasets, Parquet files, and local processing databases are excluded from GitHub. See diagram: [17_parquet_storage_layout.svg](../diagrams/17_parquet_storage_layout.svg).
