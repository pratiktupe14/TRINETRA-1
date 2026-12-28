"""Centralized, typed, immutable configuration for TRINETRA v3.0 (Phase 9.0B).

Precedence (highest -> lowest):
1. Explicit overrides passed to `load_v3_config(overrides=...)`
2. Environment variables (`TRINETRA_*`)
3. Safe defaults (zero hardcoded developer-specific absolute paths)
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from shield_rca.v3.core.exceptions import V3ConfigError
from shield_rca.v3.core.version import CONFIG_SCHEMA_VERSION

VALID_RESOURCE_PROFILES = frozenset(
    {
        "LIGHTWEIGHT_DEVELOPMENT",
        "DATASET_DISCOVERY",
        "ARCHIVE_VERIFICATION",
        "DATA_PREPROCESSING",
        "CPU_MODEL_TRAINING",
        "GPU_MODEL_TRAINING",
        "BROWSER_VALIDATION",
        "ISOLATED_VM_LAB",
        "MULTI_ENDPOINT_LAB",
    }
)

_SECRET_SUBSTRINGS = ("TOKEN", "SECRET", "PASSWORD", "KEY", "CREDENTIAL", "PASS")


def _parse_bool(raw: str | bool | None, default: bool) -> bool:
    if raw is None:
        return default
    if isinstance(raw, bool):
        return raw
    val = str(raw).strip().lower()
    if val in {"1", "true", "yes", "on"}:
        return True
    if val in {"0", "false", "no", "off"}:
        return False
    raise V3ConfigError(f"Invalid boolean configuration value: {raw!r}")


def _parse_positive_int(raw: Any, name: str, default: int, *, min_val: int = 1, max_val: int = 3600) -> int:
    if raw is None or raw == "":
        return default
    try:
        v = int(raw)
    except (TypeError, ValueError) as exc:
        raise V3ConfigError(f"Configuration {name} must be an integer, got {raw!r}") from exc
    if v < min_val or v > max_val:
        raise V3ConfigError(f"Configuration {name} must be between {min_val} and {max_val}, got {v}")
    return v


def _opt_path(raw: str | Path | None) -> Path | None:
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    return Path(s)


@dataclass(frozen=True)
class V3Config:
    """Immutable validated configuration snapshot for TRINETRA v3.0."""

    schema_version: str = CONFIG_SCHEMA_VERSION
    v3_enabled: bool = True
    safe_mode: bool = True
    host_execution_disabled: bool = True
    autonomous_production_remediation: bool = False
    dataset_root: Path | None = None
    v3_data_root: Path | None = None
    backup_root: Path | None = None
    lab_root: Path | None = None
    research_root: Path | None = None
    log_root: Path | None = None
    cache_root: Path | None = None
    temp_root: Path | None = None
    resource_profile: str = "LIGHTWEIGHT_DEVELOPMENT"
    resource_cache_ttl_s: int = 5
    registry_cache_ttl_s: int = 30
    max_concurrent_jobs: int = 1
    gpu_min_free_ram_gb: float = 4.0
    gpu_min_system_free_disk_gb: float = 15.0
    warnings: tuple[str, ...] = field(default_factory=tuple)

    def to_sanitized_dict(self) -> dict[str, Any]:
        """Return safe configuration summary with zero secrets and explicit availability."""
        def _path_info(p: Path | None) -> dict[str, Any]:
            if p is None:
                return {"configured": False, "exists": False, "status": "UNCONFIGURED"}
            exists = False
            try:
                exists = p.exists()
            except OSError:
                exists = False
            return {
                "configured": True,
                "name": p.name or str(p),
                "exists": exists,
                "status": "AVAILABLE" if exists else "MISSING",
            }

        return {
            "schema_version": self.schema_version,
            "v3_enabled": self.v3_enabled,
            "safe_mode": self.safe_mode,
            "host_execution_disabled": self.host_execution_disabled,
            "autonomous_production_remediation": self.autonomous_production_remediation,
            "resource_profile": self.resource_profile,
            "resource_cache_ttl_s": self.resource_cache_ttl_s,
            "registry_cache_ttl_s": self.registry_cache_ttl_s,
            "max_concurrent_jobs": self.max_concurrent_jobs,
            "gpu_min_free_ram_gb": self.gpu_min_free_ram_gb,
            "gpu_min_system_free_disk_gb": self.gpu_min_system_free_disk_gb,
            "roots": {
                "dataset_root": _path_info(self.dataset_root),
                "v3_data_root": _path_info(self.v3_data_root),
                "backup_root": _path_info(self.backup_root),
                "lab_root": _path_info(self.lab_root),
                "research_root": _path_info(self.research_root),
                "log_root": _path_info(self.log_root),
                "cache_root": _path_info(self.cache_root),
                "temp_root": _path_info(self.temp_root),
            },
            "warnings": list(self.warnings),
        }


def redact_sensitive_mapping(data: Mapping[str, Any]) -> dict[str, Any]:
    """Redact any mapping keys that look like credentials, tokens, or private keys."""
    out: dict[str, Any] = {}
    for k, v in data.items():
        if any(tok in k.upper() for tok in _SECRET_SUBSTRINGS):
            out[k] = "[REDACTED]"
        elif isinstance(v, Mapping):
            out[k] = redact_sensitive_mapping(v)
        else:
            out[k] = v
    return out


def load_v3_config(
    *,
    environ: Mapping[str, str] | None = None,
    overrides: Mapping[str, Any] | None = None,
) -> V3Config:
    """Load and validate an immutable V3Config without creating directories or side effects."""
    env = dict(os.environ if environ is None else environ)
    ovr = dict(overrides or {})

    def _get(key: str, default: Any = None) -> Any:
        if key in ovr:
            return ovr[key]
        return env.get(key, default)

    v3_enabled = _parse_bool(_get("TRINETRA_V3_ENABLED"), True)

    # Safety invariants are fail-closed: cannot be weakened through v3 config.
    safe_raw = _get("SAFE_MODE")
    cyb_safe_raw = _get("CYBERHEAL_SAFE_MODE")
    safe_mode = True
    warnings: list[str] = []
    if safe_raw is not None and not _parse_bool(safe_raw, True):
        warnings.append("SAFE_MODE=false requested but overridden to True by v3 safety invariant.")
    if cyb_safe_raw is not None and not _parse_bool(cyb_safe_raw, True):
        warnings.append("CYBERHEAL_SAFE_MODE=false requested but overridden to True by v3 safety invariant.")

    profile = str(_get("TRINETRA_V3_RESOURCE_PROFILE", "LIGHTWEIGHT_DEVELOPMENT")).strip().upper()
    if profile not in VALID_RESOURCE_PROFILES:
        raise V3ConfigError(
            f"Invalid TRINETRA_V3_RESOURCE_PROFILE: {profile!r}. "
            f"Allowed: {sorted(VALID_RESOURCE_PROFILES)}"
        )

    dataset_root = _opt_path(_get("TRINETRA_DATASET_ROOT"))
    v3_data_root = _opt_path(_get("TRINETRA_V3_DATA_ROOT"))
    backup_root = _opt_path(_get("TRINETRA_BACKUP_ROOT"))
    lab_root = _opt_path(_get("TRINETRA_LAB_ROOT"))
    research_root = _opt_path(_get("TRINETRA_RESEARCH_ROOT"))

    log_root = _opt_path(_get("TRINETRA_V3_LOG_ROOT")) or (v3_data_root / "logs" if v3_data_root else None)
    cache_root = _opt_path(_get("TRINETRA_V3_CACHE_ROOT")) or (v3_data_root / "cache" if v3_data_root else None)
    temp_root = _opt_path(_get("TRINETRA_V3_TEMP_ROOT")) or (v3_data_root / "tmp" if v3_data_root else None)

    for label, p in (
        ("TRINETRA_DATASET_ROOT", dataset_root),
        ("TRINETRA_V3_DATA_ROOT", v3_data_root),
        ("TRINETRA_BACKUP_ROOT", backup_root),
        ("TRINETRA_LAB_ROOT", lab_root),
        ("TRINETRA_RESEARCH_ROOT", research_root),
    ):
        if p is None:
            warnings.append(f"{label} is not configured.")
        elif not p.exists():
            warnings.append(f"{label} does not exist yet.")

    return V3Config(
        schema_version=CONFIG_SCHEMA_VERSION,
        v3_enabled=v3_enabled,
        safe_mode=safe_mode,
        host_execution_disabled=True,
        autonomous_production_remediation=False,
        dataset_root=dataset_root,
        v3_data_root=v3_data_root,
        backup_root=backup_root,
        lab_root=lab_root,
        research_root=research_root,
        log_root=log_root,
        cache_root=cache_root,
        temp_root=temp_root,
        resource_profile=profile,
        resource_cache_ttl_s=_parse_positive_int(_get("TRINETRA_V3_RESOURCE_CACHE_TTL_S"), "TRINETRA_V3_RESOURCE_CACHE_TTL_S", 5, max_val=300),
        registry_cache_ttl_s=_parse_positive_int(_get("TRINETRA_V3_REGISTRY_CACHE_TTL_S"), "TRINETRA_V3_REGISTRY_CACHE_TTL_S", 30, max_val=3600),
        max_concurrent_jobs=_parse_positive_int(_get("TRINETRA_V3_MAX_CONCURRENT_JOBS"), "TRINETRA_V3_MAX_CONCURRENT_JOBS", 1, max_val=4),
        gpu_min_free_ram_gb=4.0,
        gpu_min_system_free_disk_gb=15.0,
        warnings=tuple(warnings),
    )
