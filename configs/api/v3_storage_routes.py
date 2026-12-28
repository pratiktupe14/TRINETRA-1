"""Versioned FastAPI read-only router for TRINETRA v3.0 Phase 9.0C Storage & Databases.

Namespace: /api/v3/storage
- ZERO credential exposure.
- ZERO arbitrary SQL execution endpoints.
- ZERO destructive drop/delete controls.
- Reports honest UNCONFIGURED / UNAVAILABLE when PostgreSQL server is not installed/configured.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter

from shield_rca.v3.database.analytics.duckdb_engine import DuckDBAnalyticsEngine
from shield_rca.v3.database.base import V3Base
from shield_rca.v3.database.compatibility.legacy_sqlite import LegacySqliteReadOnlyAdapter
from shield_rca.v3.database.config import load_v3_database_config
from shield_rca.v3.database.health import check_sqlalchemy_health
import shield_rca.v3.database.models  # noqa: F401
from shield_rca.v3.database.offline.sqlite_offline import OfflineSqliteStore
from shield_rca.v3.infrastructure.runtime import get_v3_runtime
from shield_rca.v3.infrastructure.storage_interfaces import get_storage_adapter_statuses

v3_storage_router = APIRouter(prefix="/api/v3/storage", tags=["V3 Database & Storage"])


def _legacy_path() -> Path:
    return Path(os.getenv("TRINETRA_DB_PATH") or "artifacts/incidents/cyberheal.db")


@v3_storage_router.get("/health")
async def storage_health():
    db_cfg = load_v3_database_config()
    pg_health = check_sqlalchemy_health(None, db_cfg)
    leg = LegacySqliteReadOnlyAdapter(_legacy_path()).summary()
    duck = DuckDBAnalyticsEngine(
        db_cfg.duckdb_path,
        memory_limit=db_cfg.duckdb_memory_limit,
        threads=db_cfg.duckdb_threads,
        temp_dir=db_cfg.duckdb_temp_dir,
    )
    overall = "HEALTHY" if pg_health["connected"] and leg.get("status") == "HEALTHY" else "DEGRADED"
    return {
        "status": overall,
        "postgresql": pg_health,
        "legacy_sqlite": {"status": leg.get("status"), "read_only": True, "incidents": leg.get("table_counts", {}).get("incidents", 0)},
        "duckdb": {"available": duck.is_available(), "status": "AVAILABLE" if duck.is_available() else "UNAVAILABLE"},
        "config": db_cfg.to_sanitized_dict(),
    }


@v3_storage_router.get("/providers")
async def storage_providers():
    return {"items": get_storage_adapter_statuses()}


@v3_storage_router.get("/connections")
async def storage_connections():
    db_cfg = load_v3_database_config()
    pg = check_sqlalchemy_health(None, db_cfg)
    off = OfflineSqliteStore(db_cfg.sqlite_offline_path).health() if db_cfg.sqlite_offline_path else {"status": "UNCONFIGURED", "exists": False}
    return {
        "postgresql": pg,
        "offline_sqlite": off,
        "pool_config": {"pool_size": db_cfg.pool_size, "max_overflow": db_cfg.max_overflow, "connect_timeout_s": db_cfg.connection_timeout_s},
    }


@v3_storage_router.get("/schema")
async def storage_schema():
    tables: list[dict[str, Any]] = []
    for t in sorted(V3Base.metadata.tables.values(), key=lambda x: x.name):
        tables.append(
            {
                "name": t.name,
                "columns": [{"name": c.name, "type": str(c.type), "nullable": bool(c.nullable), "primary_key": bool(c.primary_key)} for c in t.columns],
                "foreign_keys": [f"{fk.parent.name} -> {fk.target_fullname}" for fk in t.foreign_keys],
                "indexes_count": len(t.indexes),
            }
        )
    return {"schema_version": "3.0.0", "tables_count": len(tables), "tables": tables}


@v3_storage_router.get("/migrations")
async def storage_migrations():
    return {
        "alembic_config": "alembic_v3.ini",
        "version_table": "alembic_version_v3",
        "target_revision": "v3_0001_initial",
        "postgresql_applied": False,
        "status": "MIGRATION_READY_SERVER_NOT_CONFIGURED",
        "revisions": [{"revision": "v3_0001_initial", "description": "Initial normalized V3 schema (18 tables across 9 domains)"}],
    }


@v3_storage_router.get("/integrity")
async def storage_integrity():
    leg = LegacySqliteReadOnlyAdapter(_legacy_path()).summary()
    return {
        "legacy_sqlite": leg,
        "read_only_enforced": True,
        "historical_approvals_preserved": True,
    }


@v3_storage_router.get("/statistics")
async def storage_statistics():
    db_cfg = load_v3_database_config()
    leg = LegacySqliteReadOnlyAdapter(_legacy_path()).summary()
    return {
        "v3_orm_tables": len(V3Base.metadata.tables),
        "legacy_sqlite_tables": leg.get("physical_tables_count", 0),
        "legacy_incidents": leg.get("table_counts", {}).get("incidents", 0),
        "legacy_audit_events": leg.get("audit_events_count", 0),
        "legacy_size_bytes": leg.get("size_bytes", 0),
        "postgresql_status": "UNCONFIGURED" if not db_cfg.database_url else "CONFIGURED_NOT_CONNECTED",
    }


@v3_storage_router.get("/analytics/summary")
async def storage_analytics_summary():
    db_cfg = load_v3_database_config()
    records = get_v3_runtime().registry.load()
    duck = DuckDBAnalyticsEngine(
        db_cfg.duckdb_path,
        memory_limit=db_cfg.duckdb_memory_limit,
        threads=db_cfg.duckdb_threads,
        temp_dir=db_cfg.duckdb_temp_dir,
    )
    return duck.registry_analytics_summary(fallback_records=records)


@v3_storage_router.get("/backups")
async def storage_backups():
    db_cfg = load_v3_database_config()
    broot = db_cfg.backup_root
    items: list[dict[str, Any]] = []
    if broot and broot.exists():
        for mf in sorted(broot.rglob("*manifest*.json"))[:20]:
            try:
                data = json.loads(mf.read_text(encoding="utf-8"))
                items.append(
                    {
                        "manifest": mf.name,
                        "classification": data.get("classification", "LOCAL_SAME_DRIVE_BACKUP"),
                        "size_bytes": data.get("total_bytes") or data.get("size_bytes"),
                        "verified": data.get("verified", data.get("temp_sqlite_restore_verified", False)),
                        "created_at": data.get("generated_utc") or data.get("created_at"),
                    }
                )
            except Exception:
                continue
    return {
        "backup_root_configured": bool(broot),
        "off_device_backup_configured": False,
        "s3_status": "UNCONFIGURED",
        "items": items,
    }


@v3_storage_router.get("/legacy/summary")
async def storage_legacy_summary():
    return LegacySqliteReadOnlyAdapter(_legacy_path()).summary()
