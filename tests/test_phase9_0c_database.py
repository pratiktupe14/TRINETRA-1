"""Focused automated test suite for TRINETRA v3.0 Phase 9.0C Database Infrastructure.

NOTE: Real PostgreSQL server integration is honestly marked NOT_RUN because
PostgreSQL server is not installed on this Windows host (port 5432 closed).
All SQLAlchemy, Alembic, DuckDB, SQLite offline, legacy RO, migration, and backup
tests run against REAL isolated temporary databases (zero mocks).
"""

from __future__ import annotations

import hashlib
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from sqlalchemy.exc import IntegrityError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "configs"))

from shield_rca.v3.core.exceptions import V3ConfigError, V3ProtectedPathError
from shield_rca.v3.database import (
    V3Base,
    check_sqlalchemy_health,
    create_v3_engine,
    load_v3_database_config,
    make_session_factory,
    redact_database_url,
    session_scope,
)
from shield_rca.v3.database.analytics.duckdb_engine import DuckDBAnalyticsEngine
from shield_rca.v3.database.backup.db_backup import backup_sqlite_database
from shield_rca.v3.database.compatibility.legacy_sqlite import LegacySqliteReadOnlyAdapter
from shield_rca.v3.database.migration.sqlite_to_pg import migrate_legacy_snapshot_to_v3
from shield_rca.v3.database.models.schema import (
    V3DefensiveIntervention,
    V3Incident,
    V3RecoveryOutcome,
)
from shield_rca.v3.database.offline.sqlite_offline import OfflineSqliteStore
from shield_rca.v3.database.repositories.core_repos import V3IncidentRepository


def test_db_config_and_credential_redaction():
    cfg = load_v3_database_config(
        environ={
            "TRINETRA_V3_DATABASE_URL": "postgresql+psycopg://trinetra_app:SuperSecret99@127.0.0.1:5432/trinetra_v3",
            "TRINETRA_V3_DB_ENABLED": "true",
        }
    )
    san = cfg.to_sanitized_dict()
    assert "SuperSecret99" not in str(san)
    assert "[REDACTED]" in san["database_url_redacted"]
    assert redact_database_url(None) == ""
    with pytest.raises(V3ConfigError):
        load_v3_database_config(environ={"TRINETRA_V3_DATABASE_BACKEND": "oracle"})

    # Honest unconfigured health state
    unconf = load_v3_database_config(environ={})
    h = check_sqlalchemy_health(None, unconf)
    assert h["status"] == "UNCONFIGURED" and h["connected"] is False


def test_sqlalchemy_schema_constraints_and_alembic_roundtrip(tmp_path: Path):
    db_file = tmp_path / "alembic_test.db"
    url = f"sqlite:///{db_file.as_posix()}"

    al_cfg = AlembicConfig(str(PROJECT_ROOT / "alembic_v3.ini"))
    al_cfg.set_main_option("script_location", str(PROJECT_ROOT / "migrations_v3"))
    al_cfg.set_main_option("sqlalchemy.url", url)

    # Upgrade -> downgrade -> upgrade idempotent roundtrip
    command.upgrade(al_cfg, "head")
    command.downgrade(al_cfg, "base")
    command.upgrade(al_cfg, "head")

    cfg = load_v3_database_config(environ={"TRINETRA_V3_DATABASE_URL": url})
    eng = create_v3_engine(cfg)
    assert check_sqlalchemy_health(eng, cfg)["status"] == "HEALTHY"
    assert len(V3Base.metadata.tables) == 18

    sf = make_session_factory(eng)
    with session_scope(sf) as s:
        V3IncidentRepository(s).add(
            V3Incident(
                incident_id="inc_1",
                episode_id="ep_1",
                title="Test incident",
                severity="HIGH",
                status="OPEN",
                evidence_origin="CONTROLLED_FIXTURE",
            )
        )
        s.add(
            V3DefensiveIntervention(
                intervention_id="int_1",
                episode_id="ep_1",
                environment_type="DISPOSABLE_FIXTURE",
                evidence_origin="SIMULATED",
                action_taken="RATE_LIMIT_IP",
            )
        )
    # CHECK constraint MUST reject SIMULATED + VERIFIED_RECOVERED
    with pytest.raises(IntegrityError):
        with session_scope(sf) as s:
            s.add(
                V3RecoveryOutcome(
                    recovery_id="rec_bad",
                    intervention_id="int_1",
                    episode_id="ep_1",
                    evidence_origin="SIMULATED",
                    recovery_outcome="VERIFIED_RECOVERED",
                    verification_status="VERIFIED",
                    health_before=0.3,
                    health_after=0.9,
                    recovery_duration_ms=50.0,
                )
            )
    with session_scope(sf) as s:
        assert len(V3IncidentRepository(s).list_paginated()) == 1
    eng.dispose()


def test_offline_sqlite_and_protected_path_rejection(tmp_path: Path):
    protected = PROJECT_ROOT / "artifacts/incidents/cyberheal.db"
    with pytest.raises(V3ProtectedPathError):
        OfflineSqliteStore(protected)

    store = OfflineSqliteStore(tmp_path / "offline.db")
    store.initialize()
    assert store.record_event(
        local_event_id="ev1",
        endpoint_id="ep1",
        idempotency_key="idem1",
        event_type="PROC_ALERT",
        payload={"a": 1},
    ) is True
    # Duplicate idempotency key rejected cleanly
    assert store.record_event(
        local_event_id="ev2",
        endpoint_id="ep1",
        idempotency_key="idem1",
        event_type="PROC_ALERT",
        payload={"a": 2},
    ) is False
    h = store.health()
    assert h["status"] == "HEALTHY" and h["event_count"] == 1 and h["pending_sync"] == 1


def test_legacy_ro_migration_and_backup_restore(tmp_path: Path):
    # Create synthetic legacy SQLite snapshot (NEVER mutates operational cyberheal.db)
    leg_db = tmp_path / "legacy_snap.db"
    con = sqlite3.connect(str(leg_db))
    con.executescript(
        """
        CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, description TEXT);
        INSERT INTO schema_migrations VALUES (1, 'init');
        CREATE TABLE incidents (incident_id TEXT PRIMARY KEY, title TEXT, severity TEXT, status TEXT, created_ts REAL);
        INSERT INTO incidents VALUES ('INC-1', 'Test', 'HIGH', 'CLOSED', 1700000000.0);
        CREATE TABLE audit_events (seq INTEGER PRIMARY KEY, event_id TEXT, incident_id TEXT, event_category TEXT, actor_or_component TEXT, event_ts REAL, payload_json TEXT, prev_event_hash TEXT, event_hash TEXT);
        INSERT INTO audit_events VALUES (1, 'E-1', 'INC-1', 'SYS', 'agent', 1700000000.0, '{}', '0000', 'aaaa');
        INSERT INTO audit_events VALUES (2, 'E-2', 'INC-1', 'SYS', 'agent', 1700000001.0, '{}', 'aaaa', 'bbbb');
        CREATE TABLE human_approvals (approval_id TEXT PRIMARY KEY, proposal_id TEXT, incident_id TEXT, decision TEXT, authorized_actor TEXT, expires_ts REAL, decided_ts REAL, created_ts REAL);
        INSERT INTO human_approvals VALUES ('AP-1', 'P-1', 'INC-1', 'PENDING', 'op', 1700000000.0, NULL, 1700000000.0);
        """
    )
    con.commit()
    con.close()
    before_sha = hashlib.sha256(leg_db.read_bytes()).hexdigest()

    leg_sum = LegacySqliteReadOnlyAdapter(leg_db).summary()
    assert leg_sum["status"] == "HEALTHY" and leg_sum["audit_chain_broken_links"] == 0
    assert leg_sum["approval_counts_without_expiry"]["PENDING"] == 1
    assert hashlib.sha256(leg_db.read_bytes()).hexdigest() == before_sha

    # Migrate dry-run & real into isolated V3 SQLite target
    v3_db = tmp_path / "v3_target.db"
    cfg = load_v3_database_config(environ={"TRINETRA_V3_DATABASE_URL": f"sqlite:///{v3_db.as_posix()}"})
    eng = create_v3_engine(cfg)
    V3Base.metadata.create_all(eng)
    sf = make_session_factory(eng)

    dry = migrate_legacy_snapshot_to_v3(leg_db, sf, dry_run=True)
    assert dry["mode"] == "DRY_RUN"
    run1 = migrate_legacy_snapshot_to_v3(leg_db, sf, dry_run=False)
    assert run1["inserted"]["incidents"] == 1 and run1["inserted"]["audit_events"] == 2
    # Idempotent re-run inserts 0 duplicates
    run2 = migrate_legacy_snapshot_to_v3(leg_db, sf, dry_run=False)
    assert run2["inserted"]["incidents"] == 0 and run2["skipped_duplicates"]["incidents"] == 1

    # Verify historical PENDING approval was forced to HISTORICAL_EXPIRED (inactive)
    with session_scope(sf) as s:
        from shield_rca.v3.database.models.schema import V3ApprovalRecord
        ap = s.query(V3ApprovalRecord).filter_by(legacy_approval_id="AP-1").one()
        assert ap.is_historical_import is True and ap.status == "HISTORICAL_EXPIRED"
    eng.dispose()

    # Backup + isolated temp restore verification
    b_meta = backup_sqlite_database(leg_db, tmp_path / "backups", label="snap")
    assert b_meta["verified"] is True and b_meta["fk_violations"] == 0


def test_duckdb_analytics_and_storage_api(tmp_path: Path):
    duck = DuckDBAnalyticsEngine(tmp_path / "analytics.duckdb", memory_limit="128MB", threads=2, temp_dir=tmp_path / "dtmp")
    assert duck.is_available() is True
    sample = [
        {"dataset_id": "d1", "category": "NETWORK_SECURITY", "classification": "ORIGINAL_RAW", "availability_status": "VERIFIED", "compressed_size_bytes": 1000, "label_available": True, "training_eligible": True, "license_status": "MIT"},
        {"dataset_id": "d2", "category": "VULNERABILITY_INTELLIGENCE", "classification": "KNOWLEDGE_BASE", "availability_status": "VERIFIED", "compressed_size_bytes": 500, "label_available": False, "training_eligible": False, "license_status": "CC0"},
    ]
    ing = duck.ingest_registry_records(sample)
    assert ing["status"] == "OK" and ing["ingested"] == 2
    agg = duck.registry_analytics_summary()
    assert agg["status"] == "HEALTHY" and agg["total_entries"] == 2 and agg["total_size_bytes"] == 1500
    assert agg["training_eligible_count"] == 1

    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from api.v3_storage_routes import v3_storage_router

    app = FastAPI()
    app.include_router(v3_storage_router)
    client = TestClient(app)
    for ep in [
        "/api/v3/storage/health",
        "/api/v3/storage/providers",
        "/api/v3/storage/connections",
        "/api/v3/storage/schema",
        "/api/v3/storage/migrations",
        "/api/v3/storage/integrity",
        "/api/v3/storage/statistics",
        "/api/v3/storage/analytics/summary",
        "/api/v3/storage/backups",
        "/api/v3/storage/legacy/summary",
    ]:
        r = client.get(ep)
        assert r.status_code == 200, f"{ep} returned {r.status_code}"
    assert client.get("/api/v3/storage/schema").json()["tables_count"] == 18
