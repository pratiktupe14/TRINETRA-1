"""Unified Data Engineering service (Parquet inventory, DuckDB summaries & provenance)."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.data_engineering.adapters import DATASET_ADAPTERS
from shield_rca.v3.data_engineering.schemas import list_schemas


def scan_processed_parquet(processed_root: Path) -> list[dict[str, Any]]:
    if not processed_root.exists():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(processed_root.rglob("*.parquet")):
        st = p.stat()
        out.append(
            {
                "relative_path": p.relative_to(processed_root).as_posix(),
                "size_bytes": st.st_size,
                "modified_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(st.st_mtime)),
            }
        )
    return out


def query_parquet_summary_duckdb(parquet_path: Path, *, memory_limit: str = "256MB", threads: int = 2) -> dict[str, Any]:
    """Bounded read-only DuckDB analytical summary over an approved Parquet file (NO arbitrary SQL)."""
    import duckdb

    t0 = time.perf_counter_ns()
    con = duckdb.connect(":memory:")
    try:
        con.execute(f"SET memory_limit = '{memory_limit}'")
        con.execute(f"SET threads TO {max(1, min(threads, 4))}")
        p_str = str(parquet_path.resolve())
        row_cnt = int(con.execute("SELECT COUNT(*) FROM read_parquet(?)", [p_str]).fetchone()[0])
        schema_rows = con.execute("DESCRIBE SELECT * FROM read_parquet(?)", [p_str]).fetchall()
        lat_ms = (time.perf_counter_ns() - t0) / 1e6
        return {
            "file": parquet_path.name,
            "row_count": row_cnt,
            "column_count": len(schema_rows),
            "columns": [{"name": r[0], "type": r[1]} for r in schema_rows],
            "latency_ms": round(lat_ms, 3),
        }
    finally:
        con.close()


def load_processed_manifest(dataset_root: Path | None) -> dict[str, Any]:
    if not dataset_root:
        return {"items": [], "status": "UNCONFIGURED"}
    mf = dataset_root / "12_processed" / "manifests" / "processed_manifest.json"
    if not mf.exists():
        return {"items": [], "status": "EMPTY"}
    try:
        return json.loads(mf.read_text(encoding="utf-8"))
    except Exception:
        return {"items": [], "status": "ERROR"}


def get_overview(dataset_root: Path | None) -> dict[str, Any]:
    proc_root = (dataset_root / "12_processed" / "parquet") if dataset_root else None
    artifacts = scan_processed_parquet(proc_root) if proc_root else []
    mf = load_processed_manifest(dataset_root)
    return {
        "phase": "9.0D",
        "adapters_count": len(DATASET_ADAPTERS),
        "schemas_count": len(list_schemas()),
        "parquet_artifacts_count": len(artifacts),
        "parquet_total_bytes": sum(a["size_bytes"] for a in artifacts),
        "manifest_status": mf.get("status", "OK"),
        "stack": {"parquet": "pyarrow", "lazy_transforms": "polars", "analytics": "duckdb"},
    }
