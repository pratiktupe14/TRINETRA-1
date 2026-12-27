"""Managed Endpoint Containment Orchestration Service (Phase 7.6)."""

from __future__ import annotations

import time
import uuid
from typing import Any

from .guardian_containment import GuardianEndpointIsolationPolicy
from .models import (
    ContainmentLifecycleState,
    ContainmentProposal,
    ContainmentVerificationStatus,
    DeviceEnrollmentClass,
    DeviceTrustPosture,
    ManagedEndpoint,
    RecoveryAssessment,
    RecoveryEligibility,
    TrustAssessment,
)
from .providers import discover_management_providers
from .store import ContainmentStore


class ContainmentService:
    def __init__(self, store: ContainmentStore | None = None, guardian: GuardianEndpointIsolationPolicy | None = None) -> None:
        self.store = store or ContainmentStore()
        self.guardian = guardian or GuardianEndpointIsolationPolicy()
        self._prov_cache: list[dict[str, Any]] | None = None

    def discover_providers(self, force: bool = False) -> list[dict[str, Any]]:
        if self._prov_cache is None or force:
            provs = discover_management_providers()
            for p in provs:
                self.store.save_provider(p)
            self._prov_cache = provs
        return self._prov_cache

    def enroll_endpoint(self, ep: ManagedEndpoint, *, owner_authorized: bool = False) -> dict[str, Any]:
        if not owner_authorized:
            raise PermissionError("Explicit owner authorization required to enroll a managed endpoint.")
        if ep.enrollment_class == DeviceEnrollmentClass.OBSERVED_DEVICE:
            raise ValueError("OBSERVED_DEVICE cannot be enrolled as managed without explicit elevation.")
        if ep.is_trinetra_host and ep.containment_scope.upper() != "NONE":
            raise ValueError("TRINETRA host endpoint cannot be enrolled with containment scope.")
        d = ep.model_dump()
        d["owner_authorized"] = True
        d["verified_ts"] = d["verified_ts"] or time.time()
        d["last_heartbeat_ts"] = d["last_heartbeat_ts"] or time.time()
        d["containment_state"] = ContainmentLifecycleState.REGISTERED.value
        self.store.save_endpoint(d)
        self.store.audit("ENDPOINT_ENROLLED", ep.managed_endpoint_id, f"class={ep.enrollment_class.value} provider={ep.management_provider}")
        return d

    def revoke_endpoint(self, ep_id: str) -> dict[str, Any]:
        ep = self.store.get_endpoint(ep_id)
        if not ep:
            raise ValueError("Managed endpoint not found.")
        ep["owner_authorized"] = False
        ep["enrollment_class"] = DeviceEnrollmentClass.UNVERIFIED_DEVICE.value
        ep["containment_scope"] = "NONE"
        self.store.save_endpoint(ep)
        self.store.audit("ENDPOINT_REVOKED", ep_id, "owner_authorization_revoked")
        return ep

    def assess_trust(self, ep_id: str, evidence_refs: list[str], *, provider_confirmed_threat: bool = False, suspicious_activity: bool = False) -> dict[str, Any]:
        ep = self.store.get_endpoint(ep_id)
        if not ep:
            raise ValueError("Managed endpoint not found.")
        if provider_confirmed_threat and evidence_refs:
            posture = DeviceTrustPosture.PROVIDER_CONFIRMED_THREAT
            conf = 0.90
            expl = "Provider-confirmed threat evidence present."
        elif suspicious_activity and evidence_refs:
            posture = DeviceTrustPosture.SUSPICIOUS_ACTIVITY
            conf = 0.65
            expl = "Suspicious telemetry observed; investigation recommended before containment."
        elif evidence_refs:
            posture = DeviceTrustPosture.TRUSTED_BASELINE
            conf = 0.80
            expl = "No adverse evidence found in provided references."
        else:
            posture = DeviceTrustPosture.INSUFFICIENT_EVIDENCE
            conf = 0.30
            expl = "Insufficient telemetry references provided."
        rec = TrustAssessment(
            managed_endpoint_id=ep_id,
            posture=posture,
            confidence=conf,
            evidence_refs=evidence_refs,
            missing_evidence=[] if evidence_refs else ["Recent EDR telemetry", "Process lineage"],
            explanation=expl,
        )
        d = rec.model_dump()
        self.store.save_trust(d)
        self.store.audit("TRUST_ASSESSED", rec.assessment_id, f"ep={ep_id} posture={posture.value}")
        return d

    def propose_containment(self, proposal: ContainmentProposal) -> dict[str, Any]:
        d = proposal.model_dump()
        self.store.save_proposal(d)
        self.store.audit("CONTAINMENT_PROPOSED", proposal.proposal_id, f"ep={proposal.managed_endpoint_id} env={proposal.execution_environment}")
        return d

    def execute_simulated_containment(self, proposal: ContainmentProposal, *, expected_plan_hash: str) -> dict[str, Any]:
        raw_ep = self.store.get_endpoint(proposal.managed_endpoint_id)
        ep = ManagedEndpoint(**raw_ep) if raw_ep else None
        dec = self.guardian.evaluate(proposal, ep, expected_plan_hash=expected_plan_hash)
        if not dec.allowed:
            self.store.audit("CONTAINMENT_BLOCKED", proposal.proposal_id, dec.reason)
            return {"allowed": False, "guardian": dec.to_dict()}
        ev = {
            "event_id": f"CEV-{uuid.uuid4().hex[:8].upper()}",
            "proposal_id": proposal.proposal_id,
            "managed_endpoint_id": proposal.managed_endpoint_id,
            "state": ContainmentLifecycleState.CONTAINED.value if proposal.execution_environment == "SIMULATION" else ContainmentLifecycleState.VERIFICATION_PENDING.value,
            "execution_environment": proposal.execution_environment,
            "verification_status": ContainmentVerificationStatus.INSUFFICIENT_EVIDENCE.value if proposal.execution_environment == "SIMULATION" else ContainmentVerificationStatus.VERIFICATION_PENDING.value,
            "created_ts": time.time(),
            "notes": "Simulated containment — never claims physical-host or OS-level isolation.",
        }
        self.store.save_lifecycle_event(ev)
        if raw_ep:
            raw_ep["containment_state"] = ev["state"]
            self.store.save_endpoint(raw_ep)
        self.store.audit("CONTAINMENT_SIMULATED", proposal.proposal_id, f"ev={ev['event_id']}")
        return {"allowed": True, "guardian": dec.to_dict(), "event": ev}

    def assess_recovery(self, ep_id: str, proposal_id: str, *, verified_findings: list[str], unresolved_findings: list[str]) -> dict[str, Any]:
        if unresolved_findings:
            elig = RecoveryEligibility.NOT_READY
        elif verified_findings:
            elig = RecoveryEligibility.READY_FOR_REINTEGRATION_REVIEW
        else:
            elig = RecoveryEligibility.MANUAL_REVIEW_REQUIRED
        rec = RecoveryAssessment(
            managed_endpoint_id=ep_id,
            containment_proposal_id=proposal_id,
            eligibility=elig,
            verified_findings=verified_findings,
            unresolved_findings=unresolved_findings,
            missing_evidence=[] if verified_findings else ["Post-containment verification evidence"],
            confidence=0.80 if verified_findings and not unresolved_findings else 0.45,
            recommended_next_actions=["Request human reintegration approval"] if elig == RecoveryEligibility.READY_FOR_REINTEGRATION_REVIEW else ["Resolve open findings before reintegration"],
        )
        d = rec.model_dump()
        self.store.save_recovery_assessment(d)
        self.store.audit("RECOVERY_ASSESSED", rec.assessment_id, f"ep={ep_id} eligibility={elig.value}")
        return d

    def get_overview(self) -> dict[str, Any]:
        provs = self.discover_providers()
        return {
            "safe_mode": True,
            "physical_host_isolation_enabled": False,
            "real_endpoint_lab_status": "REAL_ENDPOINT_ISOLATION_VALIDATION_PENDING",
            "providers": provs,
            "managed_endpoints_count": len(self.store.list_endpoints()),
            "trust_assessments_count": len(self.store.list_trust()),
            "proposals_count": len(self.store.list_proposals()),
            "lifecycle_events_count": len(self.store.list_lifecycle_events()),
            "recovery_assessments_count": len(self.store.list_recovery_assessments()),
            "reintegrations_count": len(self.store.list_reintegrations()),
        }


_singleton_containment: ContainmentService | None = None


def get_containment_service() -> ContainmentService:
    global _singleton_containment
    if _singleton_containment is None:
        _singleton_containment = ContainmentService()
    return _singleton_containment
