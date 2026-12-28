"""Streaming ingestion & atomic compressed Parquet writer (PyArrow + stdlib)."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any, Callable, Iterator

import pyarrow as pa
import pyarrow.parquet as pq

from shield_rca.v3.core.exceptions import V3PathSecurityError
from shield_rca.v3.data_engineering.schemas import SCHEMA_VERSION
from shield_rca.v3.data_engineering.security import (
    check_html_disguised_file,
    validate_output_parquet_path,
    validate_source_file,
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def stream_csv_batches(
    path: Path,
    *,
    batch_size: int = 5000,
    max_rows: int | None = None,
    comment_prefix: str = "",
) -> Iterator[list[dict[str, str]]]:
    """Stream CSV or CSV.GZ safely with bounded memory."""
    validate_source_file(path)
    if check_html_disguised_file(path):
        raise V3PathSecurityError(f"HTML document disguised as dataset file: {path.name}")
    opener = (lambda p: gzip.open(p, "rt", encoding="utf-8", errors="replace", newline="")) if path.suffix.lower() == ".gz" else (lambda p: open(p, "r", encoding="utf-8", errors="replace", newline=""))
    count = 0
    with opener(path) as f:
        lines = (ln for ln in f if not (comment_prefix and ln.startswith(comment_prefix)))
        reader = csv.DictReader(lines)
        batch: list[dict[str, str]] = []
        for row in reader:
            batch.append(row)
            count += 1
            if len(batch) >= batch_size:
                yield batch
                batch = []
            if max_rows is not None and count >= max_rows:
                break
        if batch:
            yield batch


def stream_log_lines_to_rows(
    path: Path,
    *,
    source_dataset: str,
    max_rows: int = 2000,
) -> list[dict[str, Any]]:
    validate_source_file(path)
    if check_html_disguised_file(path):
        raise V3PathSecurityError(f"HTML document disguised as log file: {path.name}")
    rows: list[dict[str, Any]] = []
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f, start=1):
            if i > max_rows:
                break
            rows.append(
                {
                    "line_no": i,
                    "raw_timestamp": line[:24].strip(),
                    "component": source_dataset,
                    "severity": "ERROR" if "ERROR" in line.upper() else ("WARN" if "WARN" in line.upper() else "INFO"),
                    "message": line.strip()[:512],
                    "source_dataset": source_dataset,
                }
            )
    return rows


def write_parquet_atomic(
    rows: list[dict[str, Any]],
    output_path: Path,
    *,
    allowed_root: Path,
    source_path: Path,
    source_dataset: str,
    schema_id: str,
    compression: str = "zstd",
    row_group_size: int = 5000,
    cancel_check: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Write rows atomically to compressed Parquet and return complete provenance record."""
    target = validate_output_parquet_path(output_path, allowed_root)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_suffix(".parquet.tmp")

    t0 = time.perf_counter_ns()
    if cancel_check and cancel_check():
        raise InterruptedError("Cancelled before Parquet write.")

    table = pa.Table.from_pylist(rows) if rows else pa.table({})
    try:
        pq.write_table(table, tmp_path, compression=compression, row_group_size=row_group_size)
        if cancel_check and cancel_check():
            raise InterruptedError("Cancelled before atomic commit.")
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise

    dur_ms = (time.perf_counter_ns() - t0) / 1e6
    out_bytes = target.stat().st_size
    in_bytes = source_path.stat().st_size if source_path.exists() else 0
    return {
        "source_dataset": source_dataset,
        "source_sha256": _sha256_file(source_path) if source_path.exists() else None,
        "source_bytes": in_bytes,
        "output_path": str(target.relative_to(allowed_root.resolve()).as_posix()),
        "output_sha256": _sha256_file(target),
        "output_bytes": out_bytes,
        "compression": compression,
        "compression_ratio": round(in_bytes / out_bytes, 3) if out_bytes > 0 and in_bytes > 0 else None,
        "schema_id": schema_id,
        "schema_version": SCHEMA_VERSION,
        "processing_version": "9.0D",
        "row_count": table.num_rows,
        "column_count": table.num_columns,
        "duration_ms": round(dur_ms, 3),
        "processed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
