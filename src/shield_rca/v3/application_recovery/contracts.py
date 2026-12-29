"""Typed Pydantic v2 contracts & runtime/application registries (incl. shared Win/Linux endpoint contract)."""

from __future__ import annotations

import importlib.util
import shutil
from typing import Any

from pydantic import BaseModel, Field

from .config import AppRegistrationStatus, HealthState


class EndpointPlatformContract(BaseModel):
    """Shared Windows & Linux read-only diagnostic endpoint contract (prereq 9.11)."""
    platform: str
    collection_mode: str = "AUTHORIZED_READ_ONLY"
    host_execution_enabled: bool = False
    supported_probes: list[str] = Field(default_factory=lambda: ["config_parse", "http_loopback_health", "sqlite_pragma"])


class ApplicationSpec(BaseModel):
    application_id: str
    application_name: str
    application_type: str
    runtime_type: str
    runtime_version: str
    environment_type: str = "DISPOSABLE_FIXTURE"
    platform: str = "cross-platform"
    fixture_id: str | None = None
    owner_reference: str = "trinetra_research_harness"
    health_contract: dict[str, Any] = Field(default_factory=dict)
    dependency_references: list[str] = Field(default_factory=list)
    recovery_capabilities: list[str] = Field(default_factory=list)
    verification_capabilities: list[str] = Field(default_factory=list)
    authorization_status: AppRegistrationStatus = AppRegistrationStatus.REGISTERED_FIXTURE
    schema_version: str = "app-recovery-v3.12"


class HealthObservation(BaseModel):
    application_id: str
    timestamp: float
    source: str
    state: HealthState
    measurement: Any = None
    expected: Any = None
    unit: str = ""
    evidence_class: str = "MEASURED_FIXTURE"
    confidence: float = Field(ge=0.0, le=1.0, default=0.9)
    missing_fields: list[str] = Field(default_factory=list)


def probe_runtime_compatibility() -> list[dict[str, Any]]:
    """Honest live detection of installed runtimes & libraries (zero fabricated availability)."""
    bins = {k: shutil.which(k) is not None for k in ("python", "node", "npm", "psql", "redis-server", "docker", "nginx")}
    py_mods = {m: importlib.util.find_spec(m) is not None for m in ("fastapi", "flask", "django", "yaml", "tomllib", "sqlite3", "psycopg", "redis")}
    return [
        {"runtime": "Python", "status": "AVAILABLE" if bins["python"] else "DEPENDENCY_MISSING", "mode": "REGISTERED_FIXTURE"},
        {"runtime": "FastAPI", "status": "AVAILABLE" if py_mods["fastapi"] else "DEPENDENCY_MISSING", "mode": "REGISTERED_FIXTURE"},
        {"runtime": "Flask", "status": "AVAILABLE" if py_mods["flask"] else "DEPENDENCY_MISSING", "mode": "DEPENDENCY_MISSING"},
        {"runtime": "Django", "status": "AVAILABLE" if py_mods["django"] else "DEPENDENCY_MISSING", "mode": "DEPENDENCY_MISSING"},
        {"runtime": "Node.js", "status": "AVAILABLE" if bins["node"] else "DEPENDENCY_MISSING", "mode": "REGISTERED_FIXTURE"},
        {"runtime": "Express.js", "status": "DEPENDENCY_MISSING", "mode": "DEPENDENCY_MISSING"},
        {"runtime": "React", "status": "AVAILABLE" if bins["npm"] else "DEPENDENCY_MISSING", "mode": "REGISTERED_FIXTURE"},
        {"runtime": "Next.js", "status": "DEPENDENCY_MISSING", "mode": "DEPENDENCY_MISSING"},
        {"runtime": "SQLite", "status": "AVAILABLE" if py_mods["sqlite3"] else "DEPENDENCY_MISSING", "mode": "REGISTERED_FIXTURE"},
        {"runtime": "PostgreSQL", "status": "POSTGRESQL_UNCONFIGURED" if not bins["psql"] else "AUTHORIZED_READ_ONLY", "mode": "UNCONFIGURED"},
        {"runtime": "Redis", "status": "AVAILABLE" if bins["redis-server"] else "DEPENDENCY_MISSING", "mode": "DEPENDENCY_MISSING"},
        {"runtime": "Docker", "status": "AVAILABLE" if bins["docker"] else "DEPENDENCY_MISSING", "mode": "DEPENDENCY_MISSING"},
        {"runtime": "Nginx", "status": "AVAILABLE" if bins["nginx"] else "DEPENDENCY_MISSING", "mode": "DEPENDENCY_MISSING"},
        {"runtime": "WindowsService", "status": "HOST_DISABLED", "mode": "HOST_DISABLED"},
        {"runtime": "LinuxService", "status": "UNSUPPORTED_PLATFORM", "mode": "HOST_DISABLED"},
    ]


def build_application_registry() -> list[dict[str, Any]]:
    rt_map = {r["runtime"]: r["status"] for r in probe_runtime_compatibility()}
    specs = [
        ("app_py_fixture", "Python Disposable Fixture", "PYTHON", "Python", "3.12", "fix_py_01", AppRegistrationStatus.REGISTERED_FIXTURE, ["cfg_json", "local_sqlite"]),
        ("app_fastapi_fix", "FastAPI Loopback Fixture", "API", "FastAPI", "installed", "fix_api_01", AppRegistrationStatus.REGISTERED_FIXTURE, ["cfg_json", "mock_dep"]),
        ("app_flask_fix", "Flask Fixture Contract", "API", "Flask", "missing", None, AppRegistrationStatus.DEPENDENCY_MISSING, ["cfg_json"]),
        ("app_django_fix", "Django Fixture Contract", "API", "Django", "missing", None, AppRegistrationStatus.DEPENDENCY_MISSING, ["cfg_json"]),
        ("app_node_fix", "Node.js Disposable Fixture", "NODE", "Node.js", "installed", "fix_node_01", AppRegistrationStatus.REGISTERED_FIXTURE, ["cfg_json"]),
        ("app_express_fix", "Express.js Fixture Contract", "API", "Express.js", "missing", None, AppRegistrationStatus.DEPENDENCY_MISSING, ["cfg_json"]),
        ("app_react_copy", "React Isolated Build Copy", "FRONTEND", "React", "vite-6", "fix_react_01", AppRegistrationStatus.REGISTERED_FIXTURE, ["app_fastapi_fix"]),
        ("app_next_fix", "Next.js Fixture Contract", "FRONTEND", "Next.js", "missing", None, AppRegistrationStatus.DEPENDENCY_MISSING, []),
        ("app_sqlite_tmp", "Temporary SQLite DB Fixture", "DATABASE", "SQLite", "3.x", "fix_db_01", AppRegistrationStatus.REGISTERED_FIXTURE, []),
        ("app_pg_contract", "PostgreSQL Recovery Contract", "DATABASE", "PostgreSQL", "unconfigured", None, AppRegistrationStatus.UNCONFIGURED, []),
        ("app_redis_mock", "Redis Cache Mock Contract", "CACHE", "Redis", "missing", None, AppRegistrationStatus.SIMULATED, []),
        ("app_docker_meta", "Docker Contract Metadata", "CONTAINER", "Docker", "missing", None, AppRegistrationStatus.DEPENDENCY_MISSING, []),
        ("app_nginx_meta", "Nginx Contract Metadata", "PROXY", "Nginx", "missing", None, AppRegistrationStatus.DEPENDENCY_MISSING, []),
        ("svc_win_meta", "Windows Service Metadata", "OS_SERVICE", "WindowsService", "read_only", None, AppRegistrationStatus.HOST_DISABLED, []),
        ("svc_linux_meta", "Linux Service Metadata", "OS_SERVICE", "LinuxService", "metadata", None, AppRegistrationStatus.HOST_DISABLED, []),
    ]
    out = []
    for aid, name, atype, rtype, rver, fid, status, deps in specs:
        out.append(ApplicationSpec(
            application_id=aid, application_name=name, application_type=atype,
            runtime_type=rtype, runtime_version=rver, fixture_id=fid,
            dependency_references=deps,
            recovery_capabilities=["RESTORE_FIXTURE_CONFIGURATION", "RESTART_REGISTERED_FIXTURE"] if fid else ["HUMAN_REVIEW"],
            verification_capabilities=["VERIFY_CONFIGURATION", "VERIFY_APPLICATION"] if fid else ["OBSERVE"],
            authorization_status=status,
            health_contract={"runtime_probe": rt_map.get(rtype, "UNKNOWN"), "host_execution_enabled": False},
        ).model_dump())
    return out
