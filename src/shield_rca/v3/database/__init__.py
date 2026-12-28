"""TRINETRA v3.0 database package (Phase 9.0C). Zero auto-connect on import."""

from shield_rca.v3.database.base import V3Base
from shield_rca.v3.database.config import V3DatabaseConfig, load_v3_database_config, redact_database_url
from shield_rca.v3.database.engine import create_v3_engine
from shield_rca.v3.database.health import check_sqlalchemy_health
from shield_rca.v3.database.session import make_session_factory, session_scope

__all__ = [
    "V3Base",
    "V3DatabaseConfig",
    "load_v3_database_config",
    "redact_database_url",
    "create_v3_engine",
    "check_sqlalchemy_health",
    "make_session_factory",
    "session_scope",
]
