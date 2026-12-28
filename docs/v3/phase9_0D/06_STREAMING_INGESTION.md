# 06 — Streaming Ingestion & Atomic Parquet Writes

`src/shield_rca/v3/data_engineering/ingestion.py` implements:
- `stream_csv_batches(path, batch_size, max_rows, comment_prefix)`: Supports plain `.csv` and `.csv.gz`, skipping optional `#` metadata header lines (required for FIRST EPSS).
- `stream_log_lines_to_rows(path, source_dataset, max_rows)`: Bounded line-by-line parser extracting `line_no`, `raw_timestamp`, `component`, `severity`, `message`, `source_dataset`.
- `write_parquet_atomic(...)`: Writes ZSTD-compressed PyArrow row groups to `*.parquet.tmp`, checks cancellation flag before commit, commits atomically via `os.replace()`, deletes temp file on error/cancel, and computes SHA-256 lineage for both source and output.

See diagram: [16_streaming_ingestion_flow.svg](../diagrams/16_streaming_ingestion_flow.svg).
