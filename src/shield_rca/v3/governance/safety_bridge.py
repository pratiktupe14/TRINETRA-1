"""V3 safety bridge reusing existing SAFE_MODE, Guardian, and operator-auth invariants."""

from __future__ import annotations

from typing import Mapping

from shield_rca.v3.core.config import V3Config
from shield_rca.v3.core.exceptions import V3AuthorizationError

V3_PERMISSIONS: dict[str, dict[str, str]] = {
    "read_config": {"auth": "public_sanitized", "scope": "READ_ONLY"},
    "read_dataset_metadata": {"auth": "public_sanitized", "scope": "READ_ONLY"},
    "read_resources": {"auth": "public_sanitized", "scope": "READ_ONLY"},
    "read_capabilities": {"auth": "public_sanitized", "scope": "READ_ONLY"},
    "dataset_discovery": {"auth": "operator_token", "scope": "BOUNDED_APPROVED_ROOT"},
    "checksum_verification": {"auth": "operator_token", "scope": "BOUNDED_APPROVED_ROOT"},
    "cancel_job": {"auth": "operator_token", "scope": "JOB_CONTROL"},
    "write_temp_report": {"auth": "operator_token", "scope": "TEMP_ROOT_ONLY"},
}


class V3SafetyBridge:
    """Deterministic fail-closed permission and safety-invariant verifier for V3."""

    def __init__(self, config: V3Config):
        self.config = config

    def safe_mode_status(self) -> dict[str, bool]:
        return {
            "safe_mode": bool(self.config.safe_mode),
            "host_execution_disabled": True,
            "autonomous_production_remediation": False,
            "level_4_design_only_disabled": True,
        }

    def check_permission(self, permission: str, *, operator_authenticated: bool = False) -> dict[str, str]:
        if permission not in V3_PERMISSIONS:
            raise V3AuthorizationError(f"Unknown or prohibited V3 permission: {permission!r}")
        spec = V3_PERMISSIONS[permission]
        if spec["auth"] == "operator_token" and not operator_authenticated:
            raise V3AuthorizationError(f"Permission {permission!r} requires valid operator authorization.")
        return {"permission": permission, "status": "ALLOWED", "scope": spec["scope"]}

    @staticmethod
    def verify_headers(headers: Mapping[str, str]) -> bool:
        from api.security import verify_sensitive_operator_token

        return bool(verify_sensitive_operator_token(headers))
