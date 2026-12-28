"""Bounded DuckDB analytical engine for TRINETRA v3.0 (Phase 9.0C).

Enforces memory limit, thread limit, temp dir, parameterized queries, and strictly
NO arbitrary SQL exposure to unauthenticated or frontend callers.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any


class DuckDBAnalyticsEngine:
    def __init__(
        self,
        db_path: Path | None = None,
        *,
        memory_limit: str = "256MB",
        threads: int = 2,
        temp_dir: Path | None = None,
    ):
        self.db_path = Path(db_path) if db_path else None
        self.memory_limit = memory_limit
        self.threads = max(1, min(int(threads), 8))
        self.temp_dir = Path(temp_dir) if temp_dir else None

    def is_available(self) -> bool:
        try:
            import duckdb  # noqa: F401
            return True
        except ImportError:
            return False

    def _connect(self, *, read_only: bool = False):
        import duckdb

        if self.db_path is not None and not read_only:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        target = ":memory:" if self.db_path is None else str(self.db_path)
        con = duckdb.connect(database=target, read_only=read_only)
        con.execute(f"SET memory_limit = '{self.memory_limit}'")
        con.execute(f"SET threads TO {self.threads}")
        if self.temp_dir is not None and not read_only:
            self.temp_dir.mkdir(parents=True, exist_ok=True)
            con.execute("SET temp_directory = ?", [str(self.temp_dir)])
        return con

    def ingest_registry_records(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        if not self.is_available():
            return {"status": "UNAVAILABLE", "ingested": 0}
        con = self._connect(read_only=False)
        try:
            con.execute("DROP TABLE IF EXISTS dataset_registry_snapshot")
            con.execute(
                """CREATE TABLE dataset_registry_snapshot (
                       dataset_id VARCHAR PRIMARY KEY,
                       category VARCHAR,
                       classification VARCHAR,
                       availability_status VARCHAR,
                       compressed_size_bytes BIGINT,
                       label_available BOOLEAN,
                       training_eligible BOOLEAN,
                       license_status VARCHAR
                   )"""
            )
            rows = [
                (
                    r.get("dataset_id", ""),
                    r.get("category", "UNKNOWN"),
                    r.get("classification", "UNKNOWN"),
                    r.get("availability_status", "UNKNOWN"),
                    int(r.get("compressed_size_bytes") or 0),
                    bool(r.get("label_available", False)),
                    bool(r.get("training_eligible", False)),
                    r.get("license_status", "UNKNOWN"),
                )
                for r in records
            ]
            if rows:
                con.executemany(
                    "INSERT INTO dataset_registry_snapshot VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    rows,
                )
            return {"status": "OK", "ingested": len(rows)}
        finally:
            con.close()

    def registry_analytics_summary(self, fallback_records: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        if not self.is_available():
            return {"status": "UNAVAILABLE", "detail": "duckdb package not installed."}
        t0 = time.perf_counter_ns()
        use_mem = self.db_path is None or not self.db_path.exists()
        if use_mem:
            if fallback_records is None:
                return {"status": "UNCONFIGURED", "detail": "DuckDB file not initialized yet."}
            old_path = self.db_path
            self.db_path = None
            con = self._connect(read_only=False)
            self.db_path = old_path
            try:
                con.execute(
                    """CREATE TABLE dataset_registry_snapshot (
                           dataset_id VARCHAR PRIMARY KEY,
                           category VARCHAR,
                           classification VARCHAR,
                           availability_status VARCHAR,
                           compressed_size_bytes BIGINT,
                           label_available BOOLEAN,
                           training_eligible BOOLEAN,
                           license_status VARCHAR
                       )"""
                )
                rows = [
                    (
                        r.get("dataset_id", ""),
                        r.get("category", "UNKNOWN"),
                        r.get("classification", "UNKNOWN"),
                        r.get("availability_status", "UNKNOWN"),
                        int(r.get("compressed_size_bytes") or 0),
                        bool(r.get("label_available", False)),
                        bool(r.get("training_eligible", False)),
                        r.get("license_status", "UNKNOWN"),
                    )
                    for r in fallback_records
                ]
                if rows:
                    con.executemany("INSERT INTO dataset_registry_snapshot VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
                return self._run_approved_aggregations(con, t0, mode="in_memory_ephemeral")
            finally:
                con.close()

        con = self._connect(read_only=True)
        try:
            return self._run_approved_aggregations(con, t0, mode="persistent_read_only")
        finally:
            con.close()

    def _run_approved_aggregations(self, con, t0: int, *, mode: str) -> dict[str, Any]:
        by_cat = [{"category": r[0], "count": int(r[1]), "size_bytes": int(r[2] or 0)} for r in con.execute(
            "SELECT category, COUNT(*), SUM(compressed_size_bytes) FROM dataset_registry_snapshot GROUP BY category ORDER BY COUNT(*) DESC"
        ).fetchall()]
        by_status = [{"status": r[0], "count": int(r[1])} for r in con.execute(
            "SELECT availability_status, COUNT(*) FROM dataset_registry_snapshot GROUP BY availability_status ORDER BY COUNT(*) DESC"
        ).fetchall()]
        totals = con.execute(
            "SELECT COUNT(*), COALESCE(SUM(compressed_size_bytes),0), SUM(CASE WHEN label_available THEN 1 ELSE 0 END), SUM(CASE WHEN training_eligible THEN 1 ELSE 0 END) FROM dataset_registry_snapshot"
        ).fetchone()
        lat_ms = (time.perf_counter_ns() - t0) / 1e6
        return {
            "status": "HEALTHY",
            "mode": mode,
            "memory_limit": self.memory_limit,
            "threads": self.threads,
            "latency_ms": round(lat_ms, 3),
            "total_entries": int(totals[0] or 0),
            "total_size_bytes": int(totals[1] or 0),
            "labeled_count": int(totals[2] or 0),
            "training_eligible_count": int(totals[3] or 0),
            "by_category": by_cat,
            "by_status": by_status,
            "parquet_support": "PLANNED_PHASE_9_0D",
        }
