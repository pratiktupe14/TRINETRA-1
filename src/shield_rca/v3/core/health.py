"""Foundation health aggregation using honest runtime states."""

from __future__ import annotations

import time
from typing import Any

from shield_rca.v3.core.config import V3Config
from shield_rca.v3.core.version import TRINETRA_V3_PHASE, TRINETRA_V3_VERSION


def build_foundation_health(
    *,
    config: V3Config,
    resource_snapshot: dict[str, Any],
    dataset_summary: dict[str, Any],
    capabilities: list[dict[str, Any]],
    active_jobs: int,
) -> dict[str, Any]:
    warnings: list[str] = list(config.warnings)
    avail_ram = resource_snapshot.get("available_ram_gb")
    sys_free = resource_snapshot.get("system_drive_free_gb")
    status = "HEALTHY"

    if not config.v3_enabled:
        status = "UNAVAILABLE"
        warnings.append("TRINETRA_V3_ENABLED is false.")
    elif dataset_summary.get("registry_status") in {"MISSING", "UNCONFIGURED"}:
        status = "DEGRADED"
        warnings.append(f"Dataset registry status is {dataset_summary.get('registry_status')}.")
    elif sys_free is not None and sys_free < 15.0:
        status = "DEGRADED"
        warnings.append(f"System drive free space ({sys_free:.2f} GB) is below 15 GB GPU training gate.")
    elif avail_ram is not None and avail_ram < 1.0:
        status = "RESOURCE_BLOCKED"
        warnings.append(f"Available RAM ({avail_ram:.2f} GB) is critically low.")

    if avail_ram is not None and avail_ram < 4.0:
        warnings.append(f"Available RAM ({avail_ram:.2f} GB) is below 4 GB GPU/heavy preprocessing threshold.")

    return {
        "status": status,
        "version": TRINETRA_V3_VERSION,
        "phase": TRINETRA_V3_PHASE,
        "safe_mode": config.safe_mode,
        "host_execution_disabled": config.host_execution_disabled,
        "autonomous_production_remediation": config.autonomous_production_remediation,
        "active_jobs": active_jobs,
        "capabilities_total": len(capabilities),
        "capabilities_operational": sum(
            1 for c in capabilities if c["availability"] in {"OPERATIONAL_READ_ONLY", "OPERATIONAL_FIXTURE", "AVAILABLE"}
        ),
        "capabilities_disabled": sum(
            1 for c in capabilities if c["availability"] in {"HOST_DISABLED", "DESIGN_ONLY_DISABLED", "DISABLED"}
        ),
        "datasets_total": dataset_summary.get("recognized_datasets", 0),
        "datasets_available": dataset_summary.get("available_datasets", 0),
        "datasets_missing": dataset_summary.get("missing_datasets", 0),
        "warnings": warnings,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
