"""Enterprise Identity Provider Registry, Safe Imports, Lifecycle JML, MFA, Privileged & Service Accounts."""

from __future__ import annotations

import platform
from typing import Any

from shield_rca.v3.identity_intelligence.privacy import (
    is_credential_field_name,
    pseudonymize_identity,
    redact_identity_text,
)

from .config import IdentityProviderState, IdentityType, LifecycleState, MfaComplianceState
from .models import IdentityProviderContract, IdentityRecord


def discover_identity_providers() -> list[dict[str, Any]]:
    """Honest registry separating connector contract, config, auth & live integration."""
    is_win = platform.system().lower() == "windows"
    is_lnx = platform.system().lower() == "linux"
    providers = [
        IdentityProviderContract(provider_id="idp_ad", name="Microsoft Active Directory", connector_status=IdentityProviderState.UNCONFIGURED, configuration_state=IdentityProviderState.UNCONFIGURED, authorization_state=IdentityProviderState.DISABLED, reason="Live directory connection strictly disabled; offline sanitized export only."),
        IdentityProviderContract(provider_id="idp_entra", name="Microsoft Entra ID", connector_status=IdentityProviderState.UNCONFIGURED, configuration_state=IdentityProviderState.UNCONFIGURED, authorization_state=IdentityProviderState.DISABLED, reason="No Entra tenant configured; never fabricated."),
        IdentityProviderContract(provider_id="idp_ldap", name="LDAP-Compatible Directory", connector_status=IdentityProviderState.UNCONFIGURED, configuration_state=IdentityProviderState.UNCONFIGURED, authorization_state=IdentityProviderState.DISABLED, reason="Live LDAP binds disabled."),
        IdentityProviderContract(provider_id="idp_win_local", name="Windows Local Account Metadata", connector_status=IdentityProviderState.READ_ONLY if is_win else IdentityProviderState.UNSUPPORTED_PLATFORM, configuration_state=IdentityProviderState.EXPORT_ONLY, authorization_state=IdentityProviderState.DISABLED, reason="No real account enumeration or mutations executed."),
        IdentityProviderContract(provider_id="idp_linux_meta", name="Linux Account Metadata", connector_status=IdentityProviderState.UNSUPPORTED_PLATFORM if not is_lnx else IdentityProviderState.READ_ONLY, configuration_state=IdentityProviderState.EXPORT_ONLY, authorization_state=IdentityProviderState.DISABLED, reason="Current host is Windows; Linux offline LogHub metadata only."),
        IdentityProviderContract(provider_id="idp_gws_export", name="Google Workspace Export Metadata", connector_status=IdentityProviderState.EXPORT_ONLY, configuration_state=IdentityProviderState.UNCONFIGURED, authorization_state=IdentityProviderState.DISABLED, reason="Sanitized offline export contract only."),
        IdentityProviderContract(provider_id="idp_generic_json_csv", name="Generic Sanitized CSV/JSON Fixture Import", connector_status=IdentityProviderState.AUTHORIZED, configuration_state=IdentityProviderState.SIMULATED, authorization_state=IdentityProviderState.SIMULATED, reason="Self-authored disposable synthetic fixtures only."),
    ]
    return [p.model_dump() for p in providers]


def import_sanitized_directory_records(rows: list[dict[str, Any]], *, tenant_namespace: str) -> dict[str, Any]:
    """Import sanitized offline/synthetic identity records — strips/rejects ALL credentials!"""
    if not tenant_namespace.strip():
        raise ValueError("TENANT_NAMESPACE_REQUIRED")
    imported: list[IdentityRecord] = []
    rejected_fields: set[str] = set()
    for raw in rows:
        for k in list(raw.keys()):
            if is_credential_field_name(k):
                rejected_fields.add(k)
        uid_raw = str(raw.get("username") or raw.get("id") or "unknown")
        pseudo = pseudonymize_identity(uid_raw, namespace=tenant_namespace, prefix="id")
        itype_s = str(raw.get("identity_type") or "UNKNOWN").upper()
        lstate_s = str(raw.get("lifecycle_state") or "UNKNOWN").upper()
        mfa_raw = str(raw.get("mfa_state") or "UNKNOWN").upper()
        # Critical rule: REGISTERED alone NEVER implies ENFORCED!
        mfa_state = MfaComplianceState(mfa_raw) if mfa_raw in MfaComplianceState._value2member_map_ else MfaComplianceState.UNKNOWN
        mfa_enforced = (mfa_state == MfaComplianceState.ENFORCED)
        imported.append(IdentityRecord(
            identity_ref=pseudo,
            tenant_namespace=tenant_namespace,
            identity_type=IdentityType(itype_s) if itype_s in IdentityType._value2member_map_ else IdentityType.UNKNOWN,
            lifecycle_state=LifecycleState(lstate_s) if lstate_s in LifecycleState._value2member_map_ else LifecycleState.UNKNOWN,
            department=redact_identity_text(str(raw.get("department") or "UNKNOWN")),
            owner_ref=str(raw.get("owner") or "UNASSIGNED"),
            mfa_state=mfa_state,
            mfa_enforced=mfa_enforced,
            is_privileged=bool(raw.get("is_privileged", False)),
            is_emergency_break_glass=bool(raw.get("is_emergency_break_glass", False)),
            last_activity_days_ago=int(raw["last_activity_days_ago"]) if raw.get("last_activity_days_ago") is not None else None,
            review_due=bool(raw.get("review_due", False)),
            credentials_stored=False,
        ))
    return {
        "tenant_namespace": tenant_namespace,
        "records": [r.model_dump() for r in imported],
        "credential_fields_stripped": sorted(rejected_fields),
        "passwords_stored": 0,
        "live_directory_queried": False,
    }


def apply_jml_workflow(record: IdentityRecord, event: str, *, new_department: str | None = None) -> dict[str, Any]:
    """Synthetic joiner / mover / leaver workflow (never touches real accounts)."""
    ev = event.upper()
    if ev == "JOINER":
        record.lifecycle_state = LifecycleState.ACTIVE
        rec_action = "PROVISION_FIXTURE_BASELINE_ACCESS"
    elif ev == "MOVER":
        if new_department:
            record.department = new_department
        record.review_due = True
        rec_action = "TRIGGER_ACCESS_RECERTIFICATION"
    elif ev == "LEAVER":
        if record.is_emergency_break_glass:
            return {"changed": False, "recommendation": "PROTECTED_EMERGENCY_IDENTITY_HUMAN_REVIEW", "lifecycle_state": record.lifecycle_state.value, "real_account_modified": False}
        record.lifecycle_state = LifecycleState.SUSPENDED
        rec_action = "RECOMMEND_DEPROVISIONING_FIXTURE_ONLY"
    else:
        raise ValueError(f"UNKNOWN_JML_EVENT:{event}")
    return {"changed": True, "event": ev, "lifecycle_state": record.lifecycle_state.value, "recommendation": rec_action, "real_account_modified": False}


def assess_service_account(record: IdentityRecord, *, app_dependencies: list[str], rotation_days_ago: int | None) -> dict[str, Any]:
    """Governance recommendations for service accounts (zero credentials imported)."""
    findings: list[str] = []
    if record.owner_ref in {"", "UNASSIGNED"}:
        findings.append("MISSING_BUSINESS_OWNER")
    if record.last_activity_days_ago is not None and record.last_activity_days_ago >= 90:
        findings.append("DORMANT_ACCOUNT")
    if rotation_days_ago is None:
        findings.append("MISSING_ROTATION_EVIDENCE")
    elif rotation_days_ago >= 180:
        findings.append("ROTATION_DUE")
    if record.review_due:
        findings.append("REVIEW_EXPIRED")
    return {
        "identity_ref": record.identity_ref,
        "findings": findings,
        "dependent_apps": app_dependencies,
        "credentials_imported": False,
        "real_account_modified": False,
    }
