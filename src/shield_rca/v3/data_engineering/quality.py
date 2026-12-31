"""Polars-powered data quality assessment & lazy feature preparation (Phase 9.0D)."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def assess_parquet_quality(parquet_path: Path) -> dict[str, Any]:
    """Compute row/col counts, null stats, and duplicate count lazily using Polars."""
    import polars as pl

    lf = pl.scan_parquet(parquet_path)
    df = lf.collect()
    n_rows = df.height
    n_cols = df.width
    nulls = {col: int(df[col].null_count()) for col in df.columns}
    dup_count = int(n_rows - df.unique().height) if n_rows > 0 else 0
    return {
        "file": parquet_path.name,
        "row_count": n_rows,
        "column_count": n_cols,
        "columns": df.columns,
        "null_counts": nulls,
        "total_nulls": sum(nulls.values()),
        "duplicate_rows": dup_count,
        "completeness_ratio": round(1.0 - (sum(nulls.values()) / max(1, n_rows * n_cols)), 4),
    }


def prepare_lazy_summary(parquet_path: Path, group_col: str) -> list[dict[str, Any]]:
    import polars as pl

    lf = pl.scan_parquet(parquet_path)
    res = lf.group_by(group_col).len().sort("len", descending=True).limit(20).collect()
    return res.to_dicts()
