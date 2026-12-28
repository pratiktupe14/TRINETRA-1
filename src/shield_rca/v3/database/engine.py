"""Explicit SQLAlchemy engine & pool management (zero auto-connect on import)."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine, event

from shield_rca.v3.core.exceptions import V3ConfigError
from shield_rca.v3.database.config import V3DatabaseConfig


def create_v3_engine(config: V3DatabaseConfig, *, override_url: str | None = None) -> Engine:
    url = override_url or config.database_url
    if not url:
        raise V3ConfigError("TRINETRA_V3_DATABASE_URL is not configured.")

    if url.startswith("sqlite"):
        eng = create_engine(url, future=True, connect_args={"check_same_thread": False})

        @event.listens_for(eng, "connect")
        def _set_sqlite_pragmas(dbapi_conn, _rec):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON;")
            cur.close()

        return eng

    return create_engine(
        url,
        future=True,
        pool_size=config.pool_size,
        max_overflow=config.max_overflow,
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": config.connection_timeout_s,
            "options": f"-c statement_timeout={config.statement_timeout_ms}",
        },
    )
