"""Lightweight storage interfaces (working read-only JSON manifest adapter + honest stubs)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class JsonManifestAdapter:
    """Working read-only adapter for local JSON manifests."""

    adapter_type = "JSON_MANIFEST"
    status = "AVAILABLE"

    def __init__(self, path: Path):
        self.path = path

    def exists(self) -> bool:
        return self.path.exists()

    def read(self) -> dict[str, Any] | None:
        if not self.path.exists():
            return None
        return json.loads(self.path.read_text(encoding="utf-8"))


class _PlannedStorageAdapter:
    def __init__(self, name: str, status: str, phase: str, note: str):
        self.name = name
        self.status = status
        self.phase = phase
        self.note = note

    def describe(self) -> dict[str, str]:
        return {"adapter": self.name, "status": self.status, "planned_phase": self.phase, "note": self.note}


def get_storage_adapter_statuses() -> list[dict[str, str]]:
    return [
        {"adapter": "SQLite WAL v2 (Existing)", "status": "AVAILABLE", "planned_phase": "v1/v2", "note": "Local-first compatibility & offline endpoint store; untouched by v3 foundation."},
        {"adapter": "JSON Manifest Adapter", "status": "AVAILABLE", "planned_phase": "Phase 9.0B", "note": "Read-only registry & checksum loader."},
        _PlannedStorageAdapter("PostgreSQL Adapter (SQLAlchemy/Alembic)", "PLANNED", "Phase 9.0C", "Primary centralized operational database; not installed yet.").describe(),
        {"adapter": "DuckDB Analytical Engine", "status": "AVAILABLE", "planned_phase": "Phase 9.0C/9.0D", "note": "Installed duckdb 2.0.1; bounded registry metadata analytics active; Parquet planned in Phase 9.0D."},
        _PlannedStorageAdapter("Apache Parquet Store (PyArrow/Polars)", "PLANNED", "Phase 9.0D", "Processed datasets & ML feature partitions.").describe(),
        _PlannedStorageAdapter("Redis Cache / Queue", "UNCONFIGURED", "Optional Future", "Optional bounded caching and queue infrastructure.").describe(),
        _PlannedStorageAdapter("pgvector Semantic Retrieval", "PLANNED", "Future Research", "Semantic knowledge retrieval once PostgreSQL is deployed.").describe(),
        _PlannedStorageAdapter("S3-Compatible Object Storage", "UNCONFIGURED", "Future Backup", "Independent off-device backups & large artifacts.").describe(),
    ]
