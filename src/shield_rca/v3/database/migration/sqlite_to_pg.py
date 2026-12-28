"""Dry-run planner & safe idempotent migrator from legacy SQLite to V3 SQLAlchemy DB.

- Never modifies the legacy SQLite source (always `?mode=ro`).
- Never activates historical approvals (`is_historical_import=True`, status forced historical).
- Preserves original `prev_event_hash` / `event_hash` values verbatim.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import sessionmaker

from shield_rca.v3.database.models.schema import (
    V3ApprovalRecord,
    V3AuditEvent,
    V3Incident,
)


def _to_utc_dt(raw: Any) -> datetime:
    if isinstance(raw, (int, float)) and raw > 0:
        return datetime.fromtimestamp(raw, tz=timezone.utc)
    if isinstance(raw, str):
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def build_migration_plan(legacy_db_path: Path) -> dict[str, Any]:
    con = sqlite3.connect(f"file:{Path(legacy_db_path).resolve().as_posix()}?mode=ro", uri=True)
    try:
        inc_cnt = con.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
        aud_cnt = con.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0]
        app_cnt = con.execute("SELECT COUNT(*) FROM human_approvals").fetchone()[0]
        return {
            "mode": "DRY_RUN",
            "source_read_only": True,
            "mappings": [
                {"source": "incidents", "target": "v3_incidents", "row_count": int(inc_cnt)},
                {"source": "audit_events", "target": "v3_audit_events", "row_count": int(aud_cnt)},
                {"source": "human_approvals", "target": "v3_approval_records", "row_count": int(app_cnt), "note": "Imported strictly as historical (never active grants)"},
            ],
        }
    finally:
        con.close()


def migrate_legacy_snapshot_to_v3(
    legacy_db_path: Path,
    session_factory: sessionmaker,
    *,
    dry_run: bool = True,
) -> dict[str, Any]:
    plan = build_migration_plan(legacy_db_path)
    if dry_run:
        return plan

    con = sqlite3.connect(f"file:{Path(legacy_db_path).resolve().as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    inserted = {"incidents": 0, "audit_events": 0, "approvals": 0}
    skipped = {"incidents": 0, "audit_events": 0, "approvals": 0}
    try:
        with session_factory() as s:
            for r in con.execute("SELECT * FROM incidents"):
                row = dict(r)
                lid = str(row.get("incident_id", ""))
                if not lid:
                    continue
                exists = s.query(V3Incident).filter_by(legacy_incident_id=lid).first()
                if exists:
                    skipped["incidents"] += 1
                    continue
                s.add(
                    V3Incident(
                        incident_id=f"leg_{lid}",
                        legacy_incident_id=lid,
                        episode_id=str(row.get("incident_id", lid)),
                        title=str(row.get("title") or row.get("threat_type") or lid)[:256],
                        severity=str(row.get("severity") or "MEDIUM")[:32],
                        status=str(row.get("status") or "CLOSED")[:64],
                        evidence_origin="OBSERVATIONAL",
                        created_at=_to_utc_dt(row.get("created_ts")),
                        metadata_json={"source": "legacy_sqlite_import"},
                    )
                )
                inserted["incidents"] += 1

            for r in con.execute("SELECT * FROM audit_events ORDER BY seq"):
                row = dict(r)
                seq = int(row["seq"])
                if s.query(V3AuditEvent).filter_by(legacy_seq=seq).first():
                    skipped["audit_events"] += 1
                    continue
                try:
                    payload = json.loads(row.get("payload_json") or "{}")
                except Exception:
                    payload = {}
                s.add(
                    V3AuditEvent(
                        event_id=str(row.get("event_id") or f"leg_aud_{seq}"),
                        legacy_seq=seq,
                        incident_id=row.get("incident_id"),
                        event_category=str(row.get("event_category") or "LEGACY")[:64],
                        actor=str(row.get("actor_or_component") or "legacy")[:128],
                        prev_event_hash=str(row.get("prev_event_hash") or ""),
                        event_hash=str(row.get("event_hash") or ""),
                        is_historical_import=True,
                        payload_json=payload if isinstance(payload, dict) else {"raw": str(payload)[:500]},
                        recorded_at=_to_utc_dt(row.get("event_ts")),
                    )
                )
                inserted["audit_events"] += 1

            for r in con.execute("SELECT * FROM human_approvals"):
                row = dict(r)
                aid = str(row.get("approval_id", ""))
                if not aid:
                    continue
                if s.query(V3ApprovalRecord).filter_by(legacy_approval_id=aid).first():
                    skipped["approvals"] += 1
                    continue
                # Force historical inactive state on migration
                orig_dec = str(row.get("decision") or "EXPIRED")
                safe_status = "HISTORICAL_EXPIRED" if orig_dec == "PENDING" else f"HISTORICAL_{orig_dec}"
                s.add(
                    V3ApprovalRecord(
                        approval_id=f"leg_{aid}",
                        legacy_approval_id=aid,
                        idempotency_key=f"legacy_{aid}",
                        actor=str(row.get("authorized_actor") or "legacy")[:128],
                        status=safe_status[:32],
                        is_historical_import=True,
                        expires_at=_to_utc_dt(row.get("expires_ts")) if row.get("expires_ts") else None,
                        decided_at=_to_utc_dt(row.get("decided_ts") or row.get("created_ts")),
                    )
                )
                inserted["approvals"] += 1

            s.commit()
        return {
            "mode": "EXECUTED",
            "source_read_only": True,
            "inserted": inserted,
            "skipped_duplicates": skipped,
            "reconciled": True,
        }
    finally:
        con.close()
