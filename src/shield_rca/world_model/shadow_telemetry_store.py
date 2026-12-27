"""TRINETRA Phase 6.5 Isolated Shadow Telemetry SQLite Storage.

Maintains strict separation from operational `artifacts/incidents/cyberheal.db`.
Provides bounded FIFO retention, paginated historical queries, replay session
statistics, and immutable hash-linked provenance records.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

DEFAULT_SHADOW_DB_PATH = Path("artifacts/shadow_intelligence/shadow_telemetry.db")
GENESIS_HASH = "0" * 64


def _assert_isolated_shadow_db(db_path: Path) -> None:
    norm = str(db_path.resolve()).replace("\\", "/")
    if norm.endswith("/artifacts/incidents/cyberheal.db"):
        raise PermissionError(f"ISOLATION VIOLATION: Shadow telemetry cannot write to operational DB: {db_path}")


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def _utc_iso(ts: float | None = None) -> str:
    t = time.time() if ts is None else float(ts)
    return datetime.fromtimestamp(t, tz=timezone.utc).isoformat()


class ShadowTelemetryStore:
    """Thread-safe isolated SQLite WAL store for Phase 6.5 shadow intelligence."""

    def __init__(self, db_path: Path | str = DEFAULT_SHADOW_DB_PATH, max_rows: int = 5000) -> None:
        env_shadow = os.getenv("TRINETRA_SHADOW_DB_PATH", "").strip()
        resolved = Path(env_shadow) if (Path(db_path) == DEFAULT_SHADOW_DB_PATH and env_shadow) else Path(db_path)
        self.db_path = resolved
        _assert_isolated_shadow_db(self.db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.max_rows = max(50, int(max_rows))
        self._lock = threading.RLock()
        self._init_schema()

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = sqlite3.connect(str(self.db_path), timeout=15.0)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute("PRAGMA synchronous=NORMAL;")
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _init_schema(self) -> None:
        with self._tx() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS shadow_predictions (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    prediction_id TEXT UNIQUE NOT NULL,
                    replay_session_id TEXT NOT NULL,
                    source_dataset TEXT NOT NULL,
                    domain TEXT NOT NULL,
                    observation_ts REAL,
                    model_id TEXT NOT NULL,
                    model_sha256 TEXT,
                    scaler_version TEXT,
                    feature_schema_version TEXT NOT NULL,
                    current_attack_prob REAL,
                    hazard_30s REAL,
                    hazard_60s REAL,
                    hazard_120s REAL,
                    hazard_300s REAL,
                    forecast_score REAL,
                    causal_hist_residual REAL,
                    uncertainty REAL,
                    interval_low_mean REAL,
                    interval_high_mean REAL,
                    operational_risk REAL,
                    evidence_reliability REAL,
                    model_disagreement REAL,
                    alert_recommendation TEXT NOT NULL,
                    abstention_status INTEGER NOT NULL,
                    abstention_reason TEXT,
                    latency_ms REAL NOT NULL,
                    evaluation_status TEXT NOT NULL,
                    explanation_json TEXT NOT NULL,
                    payload_sha256 TEXT NOT NULL,
                    created_ts REAL NOT NULL,
                    created_at_utc TEXT NOT NULL
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_shadow_session ON shadow_predictions(replay_session_id, seq);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_shadow_domain ON shadow_predictions(domain, seq);")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS shadow_control_events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT UNIQUE NOT NULL,
                    event_type TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    details_json TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    created_ts REAL NOT NULL,
                    created_at_utc TEXT NOT NULL
                );
                """
            )

    def record_control_event(
        self,
        *,
        event_type: str,
        actor: str = "operator",
        reason: str = "",
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        ev_id = f"SHD-CTL-{uuid.uuid4().hex[:10].upper()}"
        ts = time.time()
        ts_iso = _utc_iso(ts)
        det_str = _canonical_json(details or {})
        with self._tx() as conn:
            last = conn.execute("SELECT event_hash FROM shadow_control_events ORDER BY seq DESC LIMIT 1;").fetchone()
            prev_h = str(last["event_hash"]) if last else GENESIS_HASH
            ev_h = hashlib.sha256(f"{prev_h}|{ev_id}|{event_type}|{actor}|{ts_iso}|{det_str}".encode("utf-8")).hexdigest()
            conn.execute(
                """
                INSERT INTO shadow_control_events (
                    event_id, event_type, actor, reason, details_json, prev_hash, event_hash, created_ts, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (ev_id, event_type, actor, reason, det_str, prev_h, ev_h, ts, ts_iso),
            )
        return {"event_id": ev_id, "event_type": event_type, "event_hash": ev_h, "created_at_utc": ts_iso}

    def _prepare_prediction_row(self, rec: dict[str, Any]) -> tuple[tuple[Any, ...], dict[str, Any]]:
        pred_id = str(rec.get("prediction_id") or f"SHD-PRED-{uuid.uuid4().hex[:12].upper()}")
        ts = float(rec.get("created_ts") or time.time())
        ts_iso = str(rec.get("created_at_utc") or _utc_iso(ts))
        expl = rec.get("explanation") or {}
        expl_str = expl if isinstance(expl, str) else _canonical_json(expl)
        core_for_hash = {k: v for k, v in rec.items() if k != "explanation"}
        payload_hash = hashlib.sha256((_canonical_json(core_for_hash) + "|" + expl_str).encode("utf-8")).hexdigest()
        params = (
            pred_id,
            str(rec.get("replay_session_id") or "default_session"),
            str(rec.get("source_dataset") or "unknown"),
            str(rec.get("domain") or "unknown"),
            rec.get("observation_ts"),
            str(rec.get("model_id") or "unknown"),
            rec.get("model_sha256"),
            rec.get("scaler_version"),
            str(rec.get("feature_schema_version") or "v2_280d"),
            rec.get("current_attack_prob"),
            rec.get("hazard_30s"),
            rec.get("hazard_60s"),
            rec.get("hazard_120s"),
            rec.get("hazard_300s"),
            rec.get("forecast_score"),
            rec.get("causal_hist_residual"),
            rec.get("uncertainty"),
            rec.get("interval_low_mean"),
            rec.get("interval_high_mean"),
            rec.get("operational_risk"),
            rec.get("evidence_reliability"),
            rec.get("model_disagreement"),
            str(rec.get("alert_recommendation") or "Unavailable"),
            1 if rec.get("abstention_status") else 0,
            rec.get("abstention_reason"),
            float(rec.get("latency_ms") or 0.0),
            str(rec.get("evaluation_status") or "OK"),
            expl_str,
            payload_hash,
            ts,
            ts_iso,
        )
        return params, {**rec, "prediction_id": pred_id, "payload_sha256": payload_hash, "created_at_utc": ts_iso}

    def record_prediction(self, rec: dict[str, Any]) -> dict[str, Any]:
        """Persist a single isolated shadow inference record with FIFO retention."""
        return self.record_predictions_batch([rec])[0]

    def record_predictions_batch(self, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Persist a micro-batch of isolated shadow predictions in one SQLite WAL transaction."""
        if not records:
            return []
        prepared = [self._prepare_prediction_row(r) for r in records]
        rows_params = [p[0] for p in prepared]
        out_recs = [p[1] for p in prepared]

        with self._tx() as conn:
            conn.executemany(
                """
                INSERT INTO shadow_predictions (
                    prediction_id, replay_session_id, source_dataset, domain, observation_ts,
                    model_id, model_sha256, scaler_version, feature_schema_version,
                    current_attack_prob, hazard_30s, hazard_60s, hazard_120s, hazard_300s,
                    forecast_score, causal_hist_residual, uncertainty, interval_low_mean, interval_high_mean,
                    operational_risk, evidence_reliability, model_disagreement,
                    alert_recommendation, abstention_status, abstention_reason,
                    latency_ms, evaluation_status, explanation_json, payload_sha256,
                    created_ts, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                rows_params,
            )
            cnt_row = conn.execute("SELECT COUNT(*) AS cnt FROM shadow_predictions;").fetchone()
            if cnt_row and int(cnt_row["cnt"]) > self.max_rows:
                overflow = int(cnt_row["cnt"]) - self.max_rows
                conn.execute(
                    "DELETE FROM shadow_predictions WHERE seq IN (SELECT seq FROM shadow_predictions ORDER BY seq ASC LIMIT ?);",
                    (overflow,),
                )
        return out_recs

    def query_predictions(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        domain: str | None = None,
        replay_session_id: str | None = None,
        abstained_only: bool = False,
    ) -> dict[str, Any]:
        lim = max(1, min(int(limit), 250))
        off = max(0, int(offset))
        clauses: list[str] = []
        params: list[Any] = []
        if domain:
            clauses.append("domain = ?")
            params.append(domain.strip().lower())
        if replay_session_id:
            clauses.append("replay_session_id = ?")
            params.append(replay_session_id.strip())
        if abstained_only:
            clauses.append("abstention_status = 1")
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""

        with self._tx() as conn:
            tot = int(conn.execute(f"SELECT COUNT(*) AS c FROM shadow_predictions{where};", tuple(params)).fetchone()["c"])
            rows = conn.execute(
                f"SELECT * FROM shadow_predictions{where} ORDER BY seq DESC LIMIT ? OFFSET ?;",
                (*params, lim, off),
            ).fetchall()

        items = []
        for r in rows:
            d = dict(r)
            d["abstention_status"] = bool(d["abstention_status"])
            try:
                d["explanation"] = json.loads(d.pop("explanation_json", "{}"))
            except Exception:
                d["explanation"] = {}
            items.append(d)
        return {"total": tot, "limit": lim, "offset": off, "items": items}

    def query_trajectory(self, *, replay_session_id: str | None = None, limit: int = 120) -> list[dict[str, Any]]:
        lim = max(1, min(int(limit), 500))
        with self._tx() as conn:
            if replay_session_id:
                rows = conn.execute(
                    "SELECT * FROM shadow_predictions WHERE replay_session_id = ? ORDER BY seq DESC LIMIT ?;",
                    (replay_session_id.strip(), lim),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM shadow_predictions ORDER BY seq DESC LIMIT ?;", (lim,)).fetchall()
        # Return chronological order for charting
        out = []
        for r in reversed(rows):
            d = dict(r)
            d["abstention_status"] = bool(d["abstention_status"])
            d.pop("explanation_json", None)
            out.append(d)
        return out

    def query_session_summaries(self, limit: int = 50) -> list[dict[str, Any]]:
        lim = max(1, min(int(limit), 200))
        with self._tx() as conn:
            rows = conn.execute(
                """
                SELECT
                    replay_session_id,
                    source_dataset,
                    domain,
                    COUNT(*) AS total_windows,
                    SUM(abstention_status) AS abstained_windows,
                    AVG(operational_risk) AS mean_operational_risk,
                    MAX(operational_risk) AS peak_operational_risk,
                    AVG(evidence_reliability) AS mean_reliability,
                    AVG(latency_ms) AS mean_latency_ms,
                    MIN(created_at_utc) AS first_seen_utc,
                    MAX(created_at_utc) AS last_seen_utc
                FROM shadow_predictions
                GROUP BY replay_session_id, source_dataset, domain
                ORDER BY MAX(seq) DESC
                LIMIT ?;
                """,
                (lim,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_control_events(self, limit: int = 50) -> list[dict[str, Any]]:
        lim = max(1, min(int(limit), 200))
        with self._tx() as conn:
            rows = conn.execute(
                "SELECT * FROM shadow_control_events ORDER BY seq DESC LIMIT ?;", (lim,)
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["details"] = json.loads(d.pop("details_json", "{}"))
            except Exception:
                d["details"] = {}
            out.append(d)
        return out

    def counts(self) -> dict[str, int]:
        with self._tx() as conn:
            p_cnt = int(conn.execute("SELECT COUNT(*) AS c FROM shadow_predictions;").fetchone()["c"])
            c_cnt = int(conn.execute("SELECT COUNT(*) AS c FROM shadow_control_events;").fetchone()["c"])
        return {"predictions_stored": p_cnt, "control_events_stored": c_cnt, "retention_limit": self.max_rows}
