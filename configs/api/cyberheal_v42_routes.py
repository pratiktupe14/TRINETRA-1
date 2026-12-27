"""Phase 4.2 CyberHeal Persistent Dossier, Guardian, Simulation, Rollback, RLM, Audit & NetFlow Routes."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import Response

from api.export_utils import rows_to_csv, text_to_minimal_pdf
from api.security import sanitize_filename_token
from api.models import (
    ApprovalDecisionRequest,
    CorrelateIncidentRequest,
    NetFlowAnalyzeRequest,
    RecommendationDecisionRequest,
    RLMReviewRequest,
    RollbackSimulationRequest,
)
from shield_rca.agent_orchestrator import commander_agent
from shield_rca.blockchain import blockchain_sys
from shield_rca.cyberheal.lab_environment import audit_host_isolation_capabilities, lab_registry
from shield_rca.cyberheal.simulation_env import is_safe_mode_enforced
from shield_rca.incident_approval_store import ApprovalStatus, incident_approval_store
from shield_rca.langgraph_core import AgentState
from shield_rca.netflow_surrogate.offline_integration import (
    discover_offline_netflow_sources,
    native_netflow_pipeline,
)
from shield_rca.rlm_feedback import RLM_AUTONOMOUS_MUTATION_FORBIDDEN

router = APIRouter(prefix="/api/v1", tags=["CyberHeal Phase 4.2 Operations"])

from shield_rca.config_paths import get_allowed_netflow_roots

REPO_ROOT = Path(".").resolve()
ALLOWED_NETFLOW_ROOTS = get_allowed_netflow_roots(REPO_ROOT)


def _format_dossier_markdown(dossier: dict[str, Any]) -> str:
    inc = dossier.get("incident") or {}
    lines = [
        f"# TRINETRA CyberHeal Incident Report: {inc.get('id', 'UNKNOWN')}",
        "",
        f"- **Title:** {inc.get('title', 'N/A')}",
        f"- **Target IP:** {inc.get('target_ip', 'N/A')}",
        f"- **Severity:** {inc.get('severity', 'UNKNOWN')}",
        f"- **Status:** {inc.get('status', 'UNKNOWN')}",
        f"- **Attack Stage:** {inc.get('predicted_stage', 'NORMAL')}",
        f"- **Risk Score:** {inc.get('risk_score', 0.0)}",
        f"- **Execution Mode:** SAFE_MODE=True (Isolated Simulation Only; Zero OS/Firewall Actions)",
        f"- **Candidate C Status:** UNPROMOTED (SHADOW_EVALUATION)",
        "",
        "## Root Cause Analysis & Evidence",
        f"- Diagnosis: {json.dumps(inc.get('root_causes') or [], default=str)}",
        f"- Evidence Items Persisted: {len(dossier.get('evidence', []))}",
        "",
        "## Response Proposals & Guardian Safety Decisions",
        f"- Proposals Count: {len(dossier.get('proposals', []))}",
        f"- Guardian Decisions Count: {len(dossier.get('guardian_decisions', []))}",
    ]
    for gd in dossier.get("guardian_decisions", [])[:5]:
        lines.append(
            f"  - [{gd.get('final_decision')}] Action={gd.get('action_type')} Target={gd.get('target_asset')} "
            f"Approved={gd.get('approved_for_pipeline')} Reason={gd.get('blocking_reason') or gd.get('explanation')}"
        )

    lines.extend([
        "",
        "## Human Approvals",
        f"- Approval Records: {len(dossier.get('approvals', []))}",
    ])
    for ap in dossier.get("approvals", [])[:5]:
        lines.append(
            f"  - {ap.get('id')}: status={ap.get('status')} operator={ap.get('decided_by')} hash={ap.get('plan_hash')}"
        )

    lines.extend([
        "",
        "## Simulation Executions & Verification",
        f"- Simulation Executions: {len(dossier.get('simulations', []))}",
    ])
    for ex in dossier.get("simulations", [])[:5]:
        lines.append(
            f"  - {ex.get('execution_id')}: {ex.get('simulated_action')} ({ex.get('simulation_status')}) "
            f"rolled_back={ex.get('rolled_back')}"
        )
    for ver in dossier.get("verifications", [])[:5]:
        lines.append(
            f"- Verification [{ver.get('verification_status')}]: TRR={ver.get('threat_reduction_ratio')} "
            f"ResidualRisk={ver.get('residual_risk')} Uncertainty={ver.get('remaining_uncertainty')}"
        )

    lines.extend([
        "",
        "## Hash-Linked Audit Events & RLM Records",
        f"- Audit Events: {len(dossier.get('audit_events', []))}",
        f"- Agent Execution Records: {len(dossier.get('agent_executions', []))}",
        f"- Offline RLM Records: {len(dossier.get('rlm_records', []))}",
    ])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 1. Filtered Search, Correlation & Full CyberHeal Orchestration
# ---------------------------------------------------------------------------


@router.get("/incidents/filter", summary="Search and filter persisted incidents")
def filter_incidents(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    severity: Optional[str] = Query(default=None),
    target_ip: Optional[str] = Query(default=None),
    session_id: Optional[str] = Query(default=None),
    date_from: Optional[float] = Query(default=None),
    date_to: Optional[float] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
):
    matched = incident_approval_store.filter_incidents(
        search=search,
        status_filter=status_filter,
        severity=severity,
        target_ip=target_ip,
        session_id=session_id,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )
    out = [inc.to_dict() for inc in matched]
    return {"incidents": out, "total_matched": len(out), "safe_mode": is_safe_mode_enforced()}


@router.post("/incidents/correlate", status_code=status.HTTP_201_CREATED, summary="Correlate/deduplicate alert and run CyberHeal workflow")
async def correlate_and_trigger_cyberheal(request: CorrelateIncidentRequest):
    if not is_safe_mode_enforced():
        raise HTTPException(status_code=403, detail="SAFE_MODE=True is strictly enforced.")

    inc, is_duplicate = incident_approval_store.create_or_correlate_incident(
        host_ip=request.target_ip,
        threat_category=request.attack_stage,
        evidence_type="API_CORRELATE_TRIGGER",
        title=request.title,
        severity=request.severity,
        incident_type=request.incident_type,
        risk_score=request.trajectory_risk_score,
        replay_session=request.replay_session_id,
        provenance=request.source,
        evidence_payload={
            "source": request.source,
            "trigger_decision": request.trigger_decision,
            "anomalies": request.anomalies,
        },
    )

    if is_duplicate:
        dossier = incident_approval_store.get_incident_dossier_bundle(inc.id)
        return {
            "incident": inc.to_dict(),
            "deduplicated": True,
            "dossier": dossier,
            "safe_mode": True,
        }

    state = AgentState(
        incident_id=inc.id,
        alert_payload={
            "id": inc.id,
            "source": request.source,
            "title": request.title,
            "ip": request.target_ip,
            "severity": request.severity,
            "metric": (request.anomalies[0].get("metric") if request.anomalies else "correlated_threat_anomaly"),
        },
        anomalies=list(request.anomalies),
        incident_type=request.incident_type,
        attack_stage=request.attack_stage,
        confidence_score=request.confidence_score,
        trajectory_risk_score=request.trajectory_risk_score,
        asset_criticality=request.asset_criticality,
        action_safety=request.action_safety,
        preferred_action=request.preferred_action,
        trigger_decision={"decision": request.trigger_decision} if request.trigger_decision else None,
        before_metrics=request.before_metrics,
        after_metrics=request.after_metrics,
        predictive_reasons=list(request.predictive_reasons),
        simulate_execution_failure=request.simulate_execution_failure,
        historical_replay_mode=request.historical_replay_mode,
        evidence_tier=request.evidence_tier,
        is_experimental_model=request.is_experimental_model,
        ood_detected=request.ood_detected,
        abstention_status=request.abstention_status,
        domain_compatibility=request.domain_compatibility,
        target_scope=request.target_scope,
        raw_command_override=request.raw_command_override,
        agent_timeout_s=request.agent_timeout_s,
        execution_mode=request.execution_mode,
        lab_env_id=request.lab_env_id,
        authorized_target_id=request.authorized_target_id,
        verification_criteria=request.verification_criteria,
    )

    final_state = await commander_agent.initiate_response(state)
    dossier = incident_approval_store.get_incident_dossier_bundle(inc.id)
    return {
        "incident": (incident_approval_store.get_incident(inc.id) or inc).to_dict(),
        "deduplicated": False,
        "workflow_state": final_state.model_dump() if hasattr(final_state, "model_dump") else final_state.dict(),
        "dossier": dossier,
        "safe_mode": True,
    }


# ---------------------------------------------------------------------------
# 2. Incident Dossier Sub-Resources & Rollback & Reports
# ---------------------------------------------------------------------------


def _require_incident_dossier(incident_id: str) -> dict[str, Any]:
    bundle = incident_approval_store.get_incident_dossier_bundle(incident_id)
    if bundle is None or bundle.get("incident") is None:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found")
    return bundle


@router.get("/incidents/{incident_id}/dossier", summary="Complete persisted 11-tab incident dossier bundle")
def get_incident_dossier(incident_id: str):
    return _require_incident_dossier(incident_id)


@router.get("/incidents/{incident_id}/evidence", summary="Structured supporting/conflicting/missing evidence items")
def get_incident_evidence(incident_id: str):
    bundle = _require_incident_dossier(incident_id)
    return {"incident_id": incident_id, "evidence": bundle["evidence"]}


@router.get("/incidents/{incident_id}/executions", summary="Per-agent step executions and real timings")
def get_incident_agent_executions(incident_id: str):
    bundle = _require_incident_dossier(incident_id)
    return {"incident_id": incident_id, "agent_executions": bundle["agent_executions"]}


@router.get("/incidents/{incident_id}/proposals", summary="Typed response proposals and alternative rejections")
def get_incident_proposals(incident_id: str):
    bundle = _require_incident_dossier(incident_id)
    return {"incident_id": incident_id, "proposals": bundle["proposals"]}


@router.get("/incidents/{incident_id}/guardian", summary="Authoritative Guardian checks and blast-radius decisions")
def get_incident_guardian(incident_id: str):
    bundle = _require_incident_dossier(incident_id)
    return {"incident_id": incident_id, "guardian_decisions": bundle["guardian_decisions"]}


@router.get("/incidents/{incident_id}/verification", summary="Isolated simulation executions and before-vs-after verification")
def get_incident_verification(incident_id: str):
    bundle = _require_incident_dossier(incident_id)
    return {
        "incident_id": incident_id,
        "executions": bundle.get("simulations", []),
        "simulations": bundle.get("simulations", []),
        "verifications": bundle.get("verifications", []),
        "historical_traffic_separated": True,
        "safe_mode": True,
    }


@router.post("/incidents/{incident_id}/rollback", summary="Execute simulated rollback on latest simulation execution")
def rollback_incident_simulation(incident_id: str, request: RollbackSimulationRequest):
    bundle = _require_incident_dossier(incident_id)
    sims = bundle.get("simulations", [])
    eligible = [s for s in sims if not s.get("rolled_back") and s.get("rollback_eligible", True)]
    target_sim = eligible[0] if eligible else (sims[0] if sims else None)
    if target_sim is None:
        raise HTTPException(status_code=400, detail=f"Incident '{incident_id}' has no simulation executions to roll back.")

    try:
        rb_res = commander_agent.rollback_execution(
            incident_id=incident_id,
            execution_id=target_sim["execution_id"],
            reason=request.reason,
            actor=request.operator_id,
            simulate_failure=request.simulate_rollback_failure,
        )
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    updated_bundle = incident_approval_store.get_incident_dossier_bundle(incident_id) or {}
    inc_status = (updated_bundle.get("incident") or {}).get("status", "ESCALATED")
    return {
        "incident_id": incident_id,
        "incident_status": inc_status,
        "rollback_result": rb_res,
        "safe_mode": True,
        "rollback_executions": [
            e for e in updated_bundle.get("simulations", [])
            if e.get("rolled_back") or "ROLLBACK" in str(e.get("simulation_status", ""))
        ],
        "dossier": updated_bundle,
    }


@router.get("/incidents/{incident_id}/report", summary="Export persisted incident dossier in JSON, CSV, Markdown, or PDF")
def export_incident_report(
    incident_id: str,
    format: str = Query(default="json", description="json, csv, md, or pdf"),
):
    bundle = _require_incident_dossier(incident_id)
    safe_name = sanitize_filename_token(incident_id, fallback="incident")
    fmt = format.lower().strip()
    if fmt == "json":
        content = json.dumps(bundle, indent=2, default=str)
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}_report.json"'},
        )
    if fmt == "md":
        md = _format_dossier_markdown(bundle)
        return Response(
            content=md,
            media_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}_report.md"'},
        )
    if fmt == "csv":
        inc = bundle["incident"]
        flat = [{
            "incident_id": inc.get("id"),
            "title": inc.get("title"),
            "target_ip": inc.get("target_ip"),
            "severity": inc.get("severity"),
            "status": inc.get("status"),
            "predicted_stage": inc.get("predicted_stage"),
            "risk_score": inc.get("risk_score"),
            "evidence_count": len(bundle.get("evidence", [])),
            "guardian_decisions": len(bundle.get("guardian_decisions", [])),
            "executions": len(bundle.get("simulations", [])),
            "verifications": len(bundle.get("verifications", [])),
            "rlm_records": len(bundle.get("rlm_records", [])),
        }]
        return Response(
            content=rows_to_csv(flat),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}_report.csv"'},
        )
    if fmt == "pdf":
        md = _format_dossier_markdown(bundle)
        pdf_bytes = text_to_minimal_pdf(f"TRINETRA Incident Report - {safe_name}", md)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}_report.pdf"'},
        )
    raise HTTPException(status_code=400, detail=f"Unsupported export format '{format}'. Use json, csv, md, or pdf.")


_APPROVAL_EXECUTION_LOCKS: dict[str, asyncio.Lock] = {}


@router.post("/approvals/{approval_id}/execute", summary="Resume authorized simulation execution for an approved request")
async def execute_approved_proposal(approval_id: str, request: ApprovalDecisionRequest):
    lock = _APPROVAL_EXECUTION_LOCKS.setdefault(approval_id, asyncio.Lock())
    if lock.locked():
        raise HTTPException(status_code=409, detail=f"Execution already in progress for approval '{approval_id}'")
    async with lock:
        rec = incident_approval_store.get_approval(approval_id)
        if rec is None:
            raise HTTPException(status_code=404, detail=f"Approval request '{approval_id}' not found")
        if (
            rec.is_expired
            or rec.status == ApprovalStatus.EXPIRED
            or (rec.status == ApprovalStatus.PENDING and time.time() > rec.expires_at)
        ):
            raise HTTPException(status_code=410, detail=f"Approval request '{approval_id}' has expired")
        if not request.submitted_plan_hash or request.submitted_plan_hash != rec.plan_hash:
            raise HTTPException(status_code=409, detail="Submitted plan_hash missing or mismatch; tampering rejected")

        # Prevent duplicate execution on already-resolved terminal incidents
        inc_existing = incident_approval_store.get_incident(rec.incident_id)
        if inc_existing and inc_existing.status.value in ("RESOLVED", "ROLLED_BACK"):
            raise HTTPException(status_code=409, detail=f"Incident '{rec.incident_id}' already {inc_existing.status.value}")

        # Approve first if still pending; reject cleanly if guardian vetoed or already rejected
        if rec.status.value == "PENDING":
            try:
                incident_approval_store.approve(
                    approval_id=approval_id,
                    operator_id=request.operator_id,
                    submitted_plan_hash=request.submitted_plan_hash,
                    note=request.note,
                )
            except (PermissionError, ValueError) as exc:
                raise HTTPException(status_code=409, detail=str(exc))

        latest_rec = incident_approval_store.get_approval(approval_id)
        if latest_rec is None or latest_rec.status.value != "APPROVED":
            raise HTTPException(status_code=409, detail=f"Approval '{approval_id}' is not APPROVED")

        try:
            incident_approval_store.verify_approval_plan_integrity(approval_id)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

        res_state = await commander_agent.resume_after_approval(
            approval_id=approval_id,
            operator_id=request.operator_id,
        )
        bundle = incident_approval_store.get_incident_dossier_bundle(rec.incident_id)
        return {
            "approval_id": approval_id,
            "incident_id": rec.incident_id,
            "status": res_state.status,
            "safe_mode": is_safe_mode_enforced(),
            "dossier": bundle,
        }


# ---------------------------------------------------------------------------
# 4. Audit Integrity, RLM Review Governance & Native NetFlow
# ---------------------------------------------------------------------------


@router.get("/audit/verify", summary="Verify SHA-256 hash-linked SQLite audit chain and local ledger")
def verify_audit_integrity():
    sql_check = incident_approval_store.db.verify_audit_chain()
    chain_check = blockchain_sys.verify_chain()
    schema_info = incident_approval_store.db.get_schema_info()
    integrity_check = incident_approval_store.db.run_integrity_check()
    return {
        "overall_valid": bool(
            sql_check.get("chain_valid")
            and chain_check.get("valid")
            and integrity_check.get("integrity_ok", True)
        ),
        "sqlite_audit_chain": sql_check,
        "sqlite_integrity_check": integrity_check,
        "local_hash_ledger": chain_check,
        "database_schema": schema_info,
        "safe_mode": is_safe_mode_enforced(),
    }


@router.get("/rlm/records", summary="List offline RLM reflection records and governance flags")
def list_rlm_records(limit: int = Query(default=100, ge=1, le=500)):
    records = incident_approval_store.db.query_all(
        "SELECT * FROM reflective_learning_records ORDER BY rowid DESC LIMIT ?",
        (limit,),
    )
    return {
        "records": records,
        "total": len(records),
        "autonomous_model_mutation": False,
        "rlm_mutation_forbidden_invariant": RLM_AUTONOMOUS_MUTATION_FORBIDDEN,
        "candidate_c_status": "SHADOW_EVALUATION (NOT PROMOTED)",
    }


@router.post("/rlm/records/{record_id}/review", summary="Update human governance review status for an RLM record")
def review_rlm_record(record_id: str, request: RLMReviewRequest):
    allowed = {"PENDING_REVIEW", "ACCEPTED_FOR_RESEARCH", "REJECTED", "INSUFFICIENT_EVIDENCE"}
    st = request.review_status.upper().strip()
    if st not in allowed:
        raise HTTPException(status_code=400, detail=f"Invalid review_status '{st}'. Allowed: {sorted(allowed)}")
    ok = incident_approval_store.db.update_rlm_review_status(record_id, st)
    if not ok:
        raise HTTPException(status_code=404, detail=f"RLM record '{record_id}' not found")
    return {
        "record_id": record_id,
        "review_status": st,
        "reviewed_by": request.operator_id,
        "notes": request.notes,
        "autonomous_model_mutation": False,
    }


@router.get("/rlm/intelligence", summary="Governed incident experience inventory, effectiveness analytics, and advisory recommendations")
def get_rlm_intelligence():
    from collections import Counter
    from dataclasses import asdict
    from shield_rca.cyberheal.experience_intelligence import (
        IncidentExperienceStore,
        compute_effectiveness_analytics,
    )
    from shield_rca.cyberheal.recommendation_registry import (
        AdaptiveRecommendationEngine,
        RecommendationRegistry,
    )

    exp_store = IncidentExperienceStore()
    exp_store.ingest_from_sqlite_db(incident_approval_store.db)
    all_exps = exp_store.list_experiences()
    reg = RecommendationRegistry()
    if len(reg.list_all()) == 0 and all_exps:
        AdaptiveRecommendationEngine.generate_from_experiences(all_exps, reg)

    env_counts = Counter(e.execution_environment for e in all_exps)
    rejected_exps = [e.to_dict() for e in all_exps if not e.learning_eligible]
    effectiveness = compute_effectiveness_analytics(all_exps)
    recs = [r.to_dict() for r in reg.list_all()]
    rec_status_counts = Counter(r["status"] for r in recs)

    return {
        "autonomous_model_mutation": False,
        "autonomous_policy_mutation_forbidden": True,
        "rlm_mutation_forbidden_invariant": RLM_AUTONOMOUS_MUTATION_FORBIDDEN,
        "total_experiences": len(all_exps),
        "eligible_experiences": len(all_exps) - len(rejected_exps),
        "rejected_experiences_count": len(rejected_exps),
        "rejected_experiences_sample": rejected_exps[:20],
        "experiences_by_environment": dict(env_counts),
        "effectiveness_analytics": effectiveness,
        "recommendations": recs,
        "recommendation_status_counts": dict(rec_status_counts),
        "provenance_governance": "Unverified, experimental-OOD, duplicate-fingerprint, and poisoned records excluded from learning.",
    }


@router.get("/rlm/similar", summary="Retrieve explainable similar historical incidents safely within compatible environment")
def get_similar_incidents(incident_id: str = Query(..., min_length=1), top_k: int = Query(default=3, ge=1, le=10)):
    from dataclasses import asdict
    from shield_rca.cyberheal.experience_intelligence import (
        IncidentExperienceStore,
        classify_experience_environment,
    )

    inc = incident_approval_store.get_incident(incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found")
    exp_store = IncidentExperienceStore()
    exp_store.ingest_from_sqlite_db(incident_approval_store.db)
    bundle = incident_approval_store.get_incident_dossier_bundle(incident_id) or {}
    sims = bundle.get("simulations") or []
    is_lab = any(str(s.get("execution_id", "")).startswith("LABEXEC-") for s in sims)
    env_cls = classify_experience_environment(
        execution_mode="ISOLATED_LAB" if is_lab else "SIMULATION",
        historical_replay_mode=bool(inc.source_replay_session),
    )
    matches, meta = exp_store.retrieve_similar(
        incident_type=inc.incident_type,
        attack_stage=inc.predicted_stage,
        asset_criticality="MEDIUM",
        severity=inc.severity,
        risk_score=float(inc.risk_score or 0.0),
        confidence_score=float(inc.risk_score or 0.5),
        description=inc.title,
        target_environment=env_cls.value,
        top_k=top_k,
        exclude_incident_id=incident_id,
    )
    return {
        "incident_id": incident_id,
        "target_environment": env_cls.value,
        "matches": [asdict(m) for m in matches],
        "retrieval_metadata": meta,
        "advisory_only": True,
    }


@router.post("/rlm/recommendations/{recommendation_id}/decide", summary="Approve, reject, or withdraw an advisory learning recommendation")
def decide_advisory_recommendation(recommendation_id: str, request: RecommendationDecisionRequest):
    from shield_rca.cyberheal.recommendation_registry import RecommendationRegistry
    reg = RecommendationRegistry()
    try:
        updated = reg.transition(
            recommendation_id,
            decision=request.decision,
            reviewer_id=request.operator_id,
            reason=request.reason,
            reviewer_role=request.reviewer_role,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {
        "recommendation": updated.to_dict(),
        "advisory_only": True,
        "autonomous_policy_mutation_forbidden": True,
    }


@router.get("/netflow/status", summary="Authorized offline Argus/CTU-13 Native NetFlow source inventory & boundary")
def get_netflow_status():
    sources = discover_offline_netflow_sources(REPO_ROOT)
    return {
        "safe_mode": is_safe_mode_enforced(),
        "live_capture_active": False,
        "schema_family": "NATIVE_ARGUS_NETFLOW_14D",
        "extracted_feature_dim": 31,
        "world_model_280d_compatible": False,
        "compatibility_note": (
            "Native 14-D Argus NetFlow flows route strictly through the offline 31-D NetFlowSurrogate + "
            "HostLevelAggregator pipeline and NEVER directly into the 280-D CIC-IDS2017 World Model."
        ),
        "available_sources": sources,
    }


@router.post("/netflow/analyze", summary="Analyze authorized offline Native NetFlow source")
def analyze_offline_netflow(request: NetFlowAnalyzeRequest):
    req_path = Path(request.source_path)
    resolved = req_path.resolve() if req_path.is_absolute() else (REPO_ROOT / req_path).resolve()
    allowed_roots = tuple(dict.fromkeys((*ALLOWED_NETFLOW_ROOTS, *get_allowed_netflow_roots(REPO_ROOT))))
    if not any(resolved == root or root in resolved.parents for root in allowed_roots):
        raise HTTPException(
            status_code=403,
            detail="NetFlow path outside authorized offline project or dataset directories.",
        )

    result = native_netflow_pipeline.analyze_offline_source(
        str(resolved),
        zip_member=request.zip_member,
        max_rows=request.max_rows,
        correlate_hosts=request.correlate_hosts,
        route_to_cyberheal=request.route_to_cyberheal,
    )
    if result.get("status") == "UNAVAILABLE":
        raise HTTPException(status_code=404, detail=result.get("reason", "Offline source unavailable"))
    return result


@router.get("/lab/status", summary="Host isolation capability audit & active disposable 127.0.0.1 laboratory telemetry")
def get_lab_status():
    return {
        "safe_mode": is_safe_mode_enforced(),
        "host_isolation_audit": audit_host_isolation_capabilities(),
        "active_labs": lab_registry.list_status(),
        "production_network_protected": False,
        "notice": "User-space 127.0.0.1 loopback laboratory only when explicitly started; zero host firewall changes.",
    }


@router.get("/dashboard/simulations", summary="Persisted simulation & isolated-lab executions and verification records")
def get_persisted_simulations(limit: int = Query(default=100, ge=1, le=500)):
    execs = incident_approval_store.db.query_all(
        "SELECT * FROM response_executions ORDER BY rowid DESC LIMIT ?", (limit,)
    )
    vers = incident_approval_store.db.query_all(
        "SELECT * FROM verification_records ORDER BY rowid DESC LIMIT ?", (limit,)
    )
    lab_count = sum(1 for e in execs if "LAB_ISOLATED" in str(e.get("simulation_status", "")) or str(e.get("execution_id", "")).startswith("LABEXEC-"))
    sim_count = max(0, len(execs) - lab_count)
    return {
        "executions": execs,
        "verifications": vers,
        "execution_mode_summary": {
            "simulation_count": sim_count,
            "isolated_lab_count": lab_count,
        },
        "active_labs": lab_registry.list_status(),
        "safe_mode": True,
        "historical_traffic_separated": True,
    }


@router.get("/dashboard/agent-executions", summary="Persisted per-agent execution timings and statuses from SQLite")
def get_persisted_agent_executions(limit: int = Query(default=200, ge=1, le=1000)):
    rows = incident_approval_store.db.query_all(
        "SELECT * FROM agent_executions ORDER BY rowid DESC LIMIT ?", (limit,)
    )
    return {"agent_executions": rows, "total": len(rows)}
