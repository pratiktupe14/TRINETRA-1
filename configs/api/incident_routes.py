"""Incident Response and Human-in-the-Loop Approval Routes for TRINETRA / CyberHeal AI.

Exposes versioned REST endpoints (/api/v1/incidents/* and /api/v1/approvals/*) for:
- Incident listing, creation, and deep analytical inspection.
- Agent workflow execution status and step timelines.
- Pending approval queue discovery with cryptographic plan verification.
- Human authorization, rejection, and cancellation actions.
- Evidence-based verification inspection.
- Immutable audit histories and blockchain event hashes.

Strict Architecture & Safety Rules:
- Enforces SAFE_MODE=True across all automated executions.
- Approvals are cryptographically bound to the exact remediation plan hash.
- Operates 100% offline using IncidentApprovalStore and local JSON fallback.
- Never fabricates results or mocks successful recovery without evidence.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any, List, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, status

from shield_rca.agent_orchestrator import commander_agent
from shield_rca.incident_approval_store import (
    ApprovalRecord,
    ApprovalStatus,
    IncidentApprovalStore,
    IncidentRecord,
    IncidentStatus,
    compute_plan_hash,
    incident_approval_store,
)
from shield_rca.langgraph_core import AgentState
from shield_rca.streaming import MonitoringEventType, live_monitoring_service

from .models import (
    ApprovalDecisionRequest,
    ApprovalItemResponse,
    ApprovalRejectionRequest,
    CreateIncidentRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Autonomous Incident Response & Human Approval"])


# ---------------------------------------------------------------------------
# Incidents Endpoints
# ---------------------------------------------------------------------------


@router.get(
    "/incidents",
    summary="List all incidents",
    response_description="Array of recent incidents ordered chronologically descending",
)
async def list_incidents(
    limit: int = Query(default=50, ge=1, le=500, description="Maximum number of incidents to return"),
) -> list[dict[str, Any]]:
    """List all incidents from the dual-mode repository (local store + Supabase)."""
    incidents = incident_approval_store.list_incidents(limit=limit)
    return [inc.to_dict() for inc in incidents]


@router.post(
    "/incidents",
    status_code=status.HTTP_201_CREATED,
    summary="Create a new incident",
    response_description="Created incident details and tracking ID",
)
async def create_incident(
    request: CreateIncidentRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, Any]:
    """Create a new predictive or reactive incident.

    If trigger_decision is HUMAN_REVIEW, creates a pending approval request.
    If trigger_decision is AUTO_TRIGGER and safe, initiates autonomous response in background.
    """
    incident_id = f"INC-{uuid.uuid4().hex[:8].upper()}"
    t_ip = request.target_ip or "192.168.1.100"
    trace_id = f"TRACE-{uuid.uuid4().hex[:8].upper()}"

    inc_status = (
        IncidentStatus.PENDING_APPROVAL
        if request.trigger_decision == "HUMAN_REVIEW"
        else IncidentStatus.INVESTIGATING
    )

    record = incident_approval_store.create_incident(
        incident_id=incident_id,
        title=request.title,
        severity=request.severity or "HIGH",
        incident_type=request.incident_type or "PREDICTIVE",
        target_ip=t_ip,
        trace_id=trace_id,
        risk_score=request.risk_score or 0.0,
        predicted_stage=request.predicted_stage or "NORMAL",
        status=inc_status,
    )

    # If Human Review, evaluate real GuardianSafetyEngine prior to queuing approval
    if request.trigger_decision == "HUMAN_REVIEW":
        from shield_rca.cyberheal.guardian_engine import GuardianSafetyEngine, compute_proposal_hash
        from shield_rca.threat_intel.asset_store import asset_context_store

        plan = [{"action": "block_ip", "target": t_ip, "status": "PENDING"}]
        rollback = [{"action": "unblock_ip", "target": t_ip}]
        asset = asset_context_store.get_asset(t_ip)
        resolved_crit = asset.criticality.value if asset else "MEDIUM"
        conf_proxy = max(0.75, float(request.risk_score or 0.75))
        gdec = GuardianSafetyEngine().evaluate_proposal(
            proposal_id=f"PROP-{incident_id}",
            incident_id=incident_id,
            action_type="BLOCK_IP",
            target_asset=t_ip,
            proposal_hash=compute_proposal_hash(plan),
            confidence_score=conf_proxy,
            evidence_count=1,
            asset_criticality=resolved_crit,
            action_safety="GUARDED",
            trigger_decision_type="HUMAN_REVIEW",
        )
        guardian_payload = {
            "approved": gdec.approved_for_pipeline,
            "approved_for_pipeline": gdec.approved_for_pipeline,
            "final_decision": gdec.final_decision.value,
            "risk_score": "LOW" if gdec.approved_for_pipeline else "HIGH",
            "confidence": round(conf_proxy, 4),
            "blocking_reason": gdec.blocking_reason,
            "policy_version": gdec.policy_version,
            "blast_radius": gdec.blast_radius,
            "asset_criticality": resolved_crit,
        }
        if not gdec.approved_for_pipeline:
            incident_approval_store.update_incident_status(
                incident_id=incident_id,
                new_status=IncidentStatus.BLOCKED_BY_GUARDIAN,
                reason=gdec.blocking_reason or "Blocked by Guardian policy",
                actor="GuardianSafetyEngine",
                enforce_fsm=False,
            )
            record = incident_approval_store.get_incident(incident_id) or record
        else:
            approval_rec = incident_approval_store.create_approval_request(
                incident_id=incident_id,
                remediation_plan=plan,
                rollback_plan=rollback,
                risk_score=request.risk_score or 0.0,
                predicted_stage=request.predicted_stage or "NORMAL",
                target_ip=t_ip,
                guardian_assessment=guardian_payload,
                reasons=[f"Predictive threat: {request.predicted_stage} (Risk: {(request.risk_score or 0.0):.2f})"],
                blocking_reasons=[],
            )
            record.approval_id = approval_rec.id

    # If Auto Trigger, dispatch background orchestration
    elif request.trigger_decision == "AUTO_TRIGGER":
        state = AgentState(
            incident_id=incident_id,
            alert_payload={"title": request.title, "severity": request.severity, "ip": t_ip, "trace_id": trace_id},
            incident_type=request.incident_type or "PREDICTIVE",
            trajectory_risk_score=request.risk_score or 0.85,
            attack_stage=request.predicted_stage or "INFILTRATION",
            asset_criticality="MEDIUM",
            action_safety="SAFE",
        )
        background_tasks.add_task(commander_agent.initiate_response, state)

    return record.to_dict()


@router.get(
    "/incidents/{incident_id}",
    summary="Get incident details",
    response_description="Complete incident details including anomalies, plans, results, and logs",
)
async def get_incident(incident_id: str) -> dict[str, Any]:
    """Retrieve full incident dossier including agent timeline, execution results, and verification report."""
    inc = incident_approval_store.get_incident(incident_id)
    if not inc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident '{incident_id}' not found",
        )
    return inc.to_dict()


@router.get(
    "/incidents/{incident_id}/workflow",
    summary="Get agent workflow execution status",
    response_description="Current workflow step, agent progression, and verification status",
)
async def get_incident_workflow(incident_id: str) -> dict[str, Any]:
    """Return the active multi-agent pipeline progression for an incident."""
    inc = incident_approval_store.get_incident(incident_id)
    if not inc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident '{incident_id}' not found",
        )
    return {
        "incident_id": inc.id,
        "status": inc.status.value,
        "incident_type": inc.incident_type,
        "predicted_stage": inc.predicted_stage,
        "risk_score": inc.risk_score,
        "anomalies_count": len(inc.anomalies),
        "root_causes_count": len(inc.root_causes),
        "remediation_plan": inc.remediation_plan,
        "rollback_plan": inc.rollback_plan,
        "execution_results": inc.execution_results,
        "verification_report": inc.verification_report,
        "learning_record": inc.learning_record,
        "approval_id": inc.approval_id,
        "logs_count": len(inc.logs),
    }


@router.get(
    "/incidents/{incident_id}/audit",
    summary="Get incident audit history",
    response_description="Chronological audit trail of all lifecycle events and actor actions",
)
async def get_incident_audit(incident_id: str) -> list[dict[str, Any]]:
    """Return immutable audit logs for the specified incident."""
    inc = incident_approval_store.get_incident(incident_id)
    if not inc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident '{incident_id}' not found",
        )
    return incident_approval_store.get_audit_trail(incident_id=incident_id)


# ---------------------------------------------------------------------------
# Human-in-the-Loop Approvals Endpoints
# ---------------------------------------------------------------------------


@router.get(
    "/approvals/pending",
    response_model=List[ApprovalItemResponse],
    summary="List pending human approvals",
    response_description="Queue of pending authorization requests requiring SOC decision",
)
async def list_pending_approvals() -> list[dict[str, Any]]:
    """Return all active, non-expired approval requests in the pending queue."""
    pending = incident_approval_store.list_pending_approvals()
    return [a.to_dict() for a in pending]


@router.get(
    "/approvals/{approval_id}",
    response_model=ApprovalItemResponse,
    summary="Get approval request details",
    response_description="Full approval context including proposed actions, risk, and plan hash",
)
async def get_approval(approval_id: str) -> dict[str, Any]:
    """Retrieve details for a specific approval request."""
    approval = incident_approval_store.get_approval(approval_id)
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Approval request '{approval_id}' not found",
        )
    return approval.to_dict()


@router.post(
    "/approvals/{approval_id}/approve",
    response_model=ApprovalItemResponse,
    summary="Approve pending remediation plan",
    response_description="Updated approval record confirming authorization and triggering execution",
)
async def approve_plan(
    approval_id: str,
    request: ApprovalDecisionRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, Any]:
    """Authorize a pending remediation plan.

    Validates:
    - Approval request is PENDING and unexpired.
    - Submitted plan hash matches the stored cryptographic plan hash.

    Upon authorization, dispatches ExecutorAgent and VerifierAgent in background.
    """
    try:
        record = incident_approval_store.approve(
            approval_id=approval_id,
            operator_id=request.operator_id,
            submitted_plan_hash=request.submitted_plan_hash,
            note=request.note,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except ValueError as exc:
        msg = str(exc)
        err_status = status.HTTP_410_GONE if "expired" in msg.lower() else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=err_status, detail=msg)

    # Dispatch background execution using persisted asset & Guardian metadata
    inc = incident_approval_store.get_incident(record.incident_id)
    ga = record.guardian_assessment or {}
    state = AgentState(
        incident_id=record.incident_id,
        alert_payload={"title": inc.title if inc else "Approved Incident", "ip": record.target_ip},
        incident_type=inc.incident_type if inc else "PREDICTIVE",
        trajectory_risk_score=record.risk_score,
        attack_stage=record.predicted_stage,
        remediation_plan=record.proposed_actions,
        rollback_plan=record.rollback_plan,
        guardian_approved=bool(ga.get("approved_for_pipeline", ga.get("approved", True))),
        confidence_score=float(ga.get("confidence", 0.85)),
        asset_criticality=str(ga.get("asset_criticality", "MEDIUM")),
        action_safety=str(ga.get("action_safety", "GUARDED")),
    )
    background_tasks.add_task(commander_agent.resume_after_approval, approval_id, request.operator_id, state)

    return record.to_dict()


@router.post(
    "/approvals/{approval_id}/reject",
    response_model=ApprovalItemResponse,
    summary="Reject pending remediation plan",
    response_description="Updated approval record confirming rejection and triggering RLM reflection",
)
async def reject_plan(
    approval_id: str,
    request: ApprovalRejectionRequest,
    background_tasks: BackgroundTasks,
) -> dict[str, Any]:
    """Reject a pending remediation plan.

    Marks the approval and incident as REJECTED, records the operator justification,
    and invokes ReflectiveLearningAgent in background to learn from the rejection.
    """
    try:
        record = incident_approval_store.reject(
            approval_id=approval_id,
            operator_id=request.operator_id,
            reason=request.reason,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ValueError as exc:
        msg = str(exc)
        err_status = status.HTTP_410_GONE if "expired" in msg.lower() else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=err_status, detail=msg)

    inc = incident_approval_store.get_incident(record.incident_id)
    state = AgentState(
        incident_id=record.incident_id,
        alert_payload={"title": inc.title if inc else "Rejected Incident", "ip": record.target_ip},
        incident_type=inc.incident_type if inc else "PREDICTIVE",
        trajectory_risk_score=record.risk_score,
        attack_stage=record.predicted_stage,
        remediation_plan=record.proposed_actions,
        rollback_plan=record.rollback_plan,
        rejection_reason=request.reason,
        status="REJECTED",
    )
    background_tasks.add_task(commander_agent.handle_rejection, approval_id, request.operator_id, request.reason, state)

    return record.to_dict()


@router.post(
    "/approvals/{approval_id}/cancel",
    response_model=ApprovalItemResponse,
    summary="Cancel pending approval request",
    response_description="Updated approval record confirming cancellation",
)
async def cancel_approval(
    approval_id: str,
    reason: str = Query(default="Plan superseded", description="Reason for cancellation"),
) -> dict[str, Any]:
    """Cancel a pending approval request."""
    try:
        record = incident_approval_store.cancel(approval_id=approval_id, reason=reason)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ValueError as exc:
        msg = str(exc)
        err_status = status.HTTP_410_GONE if "expired" in msg.lower() else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=err_status, detail=msg)
    return record.to_dict()


@router.post(
    "/approvals/{approval_id}/revoke",
    response_model=ApprovalItemResponse,
    summary="Revoke pending or pre-execution approval request",
    response_description="Updated approval record confirming revocation and blocking execution",
)
async def revoke_approval(
    approval_id: str,
    request: ApprovalRejectionRequest,
) -> dict[str, Any]:
    """Explicitly revoke an approval request so stale/revoked authorizations cannot execute."""
    try:
        record = incident_approval_store.revoke(
            approval_id=approval_id,
            operator_id=request.operator_id,
            reason=request.reason,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return record.to_dict()


@router.get(
    "/approvals/{approval_id}/audit",
    summary="Get approval audit history",
    response_description="Chronological audit trail of approval lifecycle state transitions",
)
async def get_approval_audit(approval_id: str) -> list[dict[str, Any]]:
    """Return immutable audit logs for the specified approval request."""
    approval = incident_approval_store.get_approval(approval_id)
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Approval request '{approval_id}' not found",
        )
    return incident_approval_store.get_audit_trail(incident_id=approval.incident_id)

