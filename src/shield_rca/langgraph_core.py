"""CyberHeal Multi-Agent Deterministic Workflow Core & State Schema (Phase 4.2).

Defines the 11 deterministic CyberHeal agents + ShieldLangGraph workflow engine:
1. IntakeAgent          - Alert normalization, provenance stamping & deduplication context
2. SentinelAgent        - Telemetry & anomaly extraction
3. ThreatIntelAgent     - 100% offline local IOC & AssetContext correlation (no outbound HTTP)
4. CausorAgent          - Structured multi-hypothesis Root Cause Analysis (evidence-separated)
5. PlannerAgent         - 5-action least-disruptive ResponseProposal + Rollback generator
6. GuardianAgent        - Authoritative 18-check safety & blast-radius gate (GuardianSafetyEngine)
7. ExecutorAgent        - Strictly isolated SAFE_MODE=True simulation execution (no OS commands)
8. VerifierAgent        - Before-vs-after simulation verification separating historical traffic
9. EscalationAgent      - Operator escalation handler
10. ReflectiveLearningAgent - Bounded retry adaptation & offline RLM persistence (no auto-retrain)
11. ScribeAgent         - Hash-linked audit closure & incident outcome finalization
"""

from __future__ import annotations

import asyncio
import json
import os
import time
import uuid
from typing import Any, Dict, List, Optional

from loguru import logger
from pydantic import BaseModel, Field

from .blockchain import blockchain_sys
from .cyberheal.guardian_engine import (
    GuardianDecisionRecord,
    GuardianDecisionType,
    GuardianSafetyEngine,
    compute_proposal_hash,
    is_safe_mode_enforced,
)
from .cyberheal.simulation_env import safe_simulation_env
from .post_verification import PostRemediationVerifier
from .threat_intel.asset_store import asset_context_store
from .threat_intel.ioc_store import threat_intel_store

try:
    from api.tracing import omium_tracer
except ImportError:
    class DummyTracer:
        def log_step(self, *args, **kwargs):
            pass

        def trace_step(self, *args, **kwargs):
            pass

    omium_tracer = DummyTracer()

DEMO_MODE = True


def _persist_evidence(
    incident_id: str,
    evidence_type: str,
    source: str,
    value: Any,
    provenance: str,
    polarity: str = "SUPPORTING",
    evidence_class: str = "MODEL_INDICATOR",
    feature_info: dict[str, Any] | None = None,
    availability: str = "AVAILABLE",
) -> None:
    try:
        from .incident_approval_store import incident_approval_store
        if incident_approval_store.get_incident(incident_id) is not None:
            meta = dict(feature_info or {})
            if availability != "AVAILABLE":
                meta["availability"] = availability
            incident_approval_store.db.add_evidence(
                incident_id=incident_id,
                evidence_type=evidence_type,
                source=source,
                value=value,
                provenance=provenance,
                polarity=polarity,
                evidence_class=evidence_class,
                feature_info=meta,
            )
    except Exception:
        pass


class AgentState(BaseModel):
    """Structured deterministic state passed across CyberHeal agents."""

    incident_id: str
    alert_payload: Dict[str, Any]
    normalized_alert: Optional[Dict[str, Any]] = None
    anomalies: List[Dict[str, Any]] = Field(default_factory=list)
    root_cause: Optional[Dict[str, Any]] = None
    confidence_score: float = 0.0
    remediation_plan: List[Dict[str, Any]] = Field(default_factory=list)
    guardian_approved: bool = False
    risk_score: str = "UNKNOWN"
    execution_results: List[Dict[str, Any]] = Field(default_factory=list)
    verification_passed: bool = False
    status: str = "OPEN"
    retry_count: int = 0
    max_retries: int = 3
    escalated: bool = False
    rlm_history: List[Dict[str, Any]] = Field(default_factory=list)
    threat_intel: Optional[Dict[str, Any]] = None
    current_step: str = "INTAKE"

    # Phase 3: TRINETRA Predictive Intelligence Integration Fields
    incident_type: str = "REACTIVE"
    trigger_decision: Optional[Dict[str, Any]] = None
    forecasted_state: Optional[List[float]] = None
    trajectory_risk_score: float = 0.0
    attack_stage: str = "NORMAL"
    top_predictive_features: List[Dict[str, Any]] = Field(default_factory=list)
    asset_criticality: str = "MEDIUM"
    action_safety: str = "UNKNOWN"
    evidence_strength: float = 0.0
    predictive_reasons: List[str] = Field(default_factory=list)
    predictive_blocking_reasons: List[str] = Field(default_factory=list)
    risk_trajectory: Optional[Dict[str, Any]] = None

    # Phase 4: Safe Remediation & Observable Verification Fields
    rollback_plan: List[Dict[str, Any]] = Field(default_factory=list)
    before_metrics: Optional[Dict[str, float]] = None
    after_metrics: Optional[Dict[str, float]] = None
    verification_report: Optional[Dict[str, Any]] = None

    # Phase 5: RLM Feedback & Offline Learning Fields
    learning_record: Optional[Dict[str, Any]] = None
    reflection_result: Optional[str] = None
    learning_recommendation: Optional[str] = None

    # Human-in-the-Loop & Approval Workflow Fields
    approval_id: Optional[str] = None
    approval_status: Optional[str] = None
    plan_hash: Optional[str] = None
    requires_human_approval: bool = False
    approved_by: Optional[str] = None
    rejection_reason: Optional[str] = None

    # Phase 4.2 Rich Evidence, Proposals, Guardian & Simulation Controls
    diagnosis_status: str = "UNDETERMINED"
    evidence_items: List[Dict[str, Any]] = Field(default_factory=list)
    response_proposal: Optional[Dict[str, Any]] = None
    guardian_decision_record: Optional[Dict[str, Any]] = None
    blast_radius_assessment: Optional[Dict[str, Any]] = None
    simulation_mode: str = "SAFE_MODE"
    simulate_execution_failure: bool = False
    historical_replay_mode: bool = False
    preferred_action: Optional[str] = None

    # Phase 6.7.1 Explicit Evidence-Tier Separation & Timeout/Experimental Guards
    evidence_tier: str = "VERIFIED_SECURITY_INCIDENT"
    is_experimental_model: bool = False
    ood_detected: bool = False
    abstention_status: bool = False
    domain_compatibility: Optional[str] = None
    target_scope: Optional[str] = None
    raw_command_override: Optional[str] = None
    agent_timeout_s: float = 15.0
    execution_token: Optional[str] = None
    execution_mode: str = "SIMULATION"  # "SIMULATION" | "ISOLATED_LAB"
    lab_env_id: Optional[str] = None
    authorized_target_id: Optional[str] = None
    verification_criteria: Optional[Dict[str, Any]] = None
    # Phase 6.8.1 Governed Reflective Learning & Similarity Intelligence
    retrieved_similar_incidents: List[Dict[str, Any]] = Field(default_factory=list)
    advisory_recommendations: List[Dict[str, Any]] = Field(default_factory=list)
    retrieval_latency_ms: float = 0.0
    operator_feedback: Optional[str] = None


def assert_execution_fenced(state: AgentState) -> None:
    """Abort stale/cancelled/timed-out agent work cooperatively before state mutation."""
    from .execution_fence import StaleExecutionError, execution_fence
    tok = getattr(state, "execution_token", None)
    if not tok:
        return
    ok, reason = execution_fence.check_active(tok)
    if not ok:
        raise StaleExecutionError(f"Aborted fenced execution ({tok}): {reason}")


class BaseAgent:
    """Base class for all CyberHeal deterministic AI agents."""

    def __init__(self, name: str, db_client=None):
        self.name = name
        self.db = db_client

    def log(self, incident_id: str, message: str):
        logger.info(f"[{self.name}] {message}")
        try:
            from .incident_approval_store import incident_approval_store
            incident_approval_store.add_log(incident_id, self.name, message)
        except Exception:
            pass

        if self.db and incident_id:
            authorized_agents = [
                "Intake", "Sentinel", "Causor", "Planner",
                "Guardian", "Executor", "Verifier", "Scribe", "Escalator",
            ]
            db_agent_name = self.name if self.name in authorized_agents else "Scribe"
            try:
                self.db.table("logs").insert({
                    "incident_id": incident_id,
                    "agent": db_agent_name,
                    "message": message,
                }).execute()
                omium_tracer.trace_step(
                    incident_id,
                    "DB_INSERT_LOG",
                    input_data={"agent": db_agent_name, "message": message},
                    output_data={"status": "success"},
                )
            except Exception as exc:
                logger.error(f"DB Log Error: {exc}")

    def run(self, state: AgentState) -> AgentState:
        raise NotImplementedError("Agents must implement the run method")


class IntakeAgent(BaseAgent):
    """Normalizes, validates target context, and registers initial alert evidence."""

    def run(self, state: AgentState) -> AgentState:
        self.log(state.incident_id, "Normalizing incoming alert and checking deduplication context.")
        source = state.alert_payload.get("source", "unknown")
        metric = state.alert_payload.get("metric", "traffic_anomaly")
        severity = state.alert_payload.get("severity", "HIGH")
        ip = state.alert_payload.get("ip", "0.0.0.0")
        state.normalized_alert = {
            "source": source,
            "metric": metric,
            "severity": severity,
            "ip": ip,
            "ingested_ts": time.time(),
        }
        ev = {
            "type": "ALERT_INTAKE",
            "class": "DIRECT_OBSERVATION" if state.incident_type == "REACTIVE" else "MODEL_INDICATOR",
            "source": source,
            "target_ip": ip,
            "metric": metric,
            "severity": severity,
            "timestamp": time.time(),
        }
        state.evidence_items.append(ev)
        _persist_evidence(
            state.incident_id,
            "ALERT_INTAKE",
            str(source),
            ev,
            provenance=f"{state.incident_type}:{source}",
            polarity="SUPPORTING",
            evidence_class=ev["class"],
        )
        return state


class SentinelAgent(BaseAgent):
    """Extracts and validates observable telemetry anomalies from state context."""

    def run(self, state: AgentState) -> AgentState:
        self.log(state.incident_id, "Analyzing telemetry for structured anomalies.")
        norm = state.normalized_alert or {}
        source = norm.get("source", state.alert_payload.get("source", "unknown"))
        if state.incident_type == "PREDICTIVE":
            anomaly = {
                "id": f"ANOM-PRED-{state.incident_id[:8]}",
                "source": source,
                "metric": norm.get("metric", "forecasted_network_drift"),
                "value": state.trajectory_risk_score if state.trajectory_risk_score > 0 else 0.0,
                "attack_stage": state.attack_stage,
                "top_features": state.top_predictive_features,
                "evidence_class": "MODEL_INDICATOR",
            }
        else:
            anomaly = {
                "id": f"ANOM-{len(state.anomalies) + 1}",
                "source": source,
                "metric": norm.get("metric", "traffic"),
                "value": state.alert_payload.get("value", 99.9),
                "evidence_class": "DIRECT_OBSERVATION",
            }
        state.anomalies.append(anomaly)
        _persist_evidence(
            state.incident_id,
            "ANOMALY_SIGNAL",
            str(source),
            anomaly,
            provenance="SentinelAgent",
            polarity="SUPPORTING" if float(anomaly.get("value") or 0.0) > 0 else "MISSING",
            evidence_class=anomaly["evidence_class"],
            feature_info={"top_predictive_features": state.top_predictive_features},
        )
        if self.db:
            self.db.table("anomalies").insert({
                "incident_id": state.incident_id,
                "source": anomaly["source"],
                "metric": anomaly["metric"],
                "value": anomaly["value"],
            }).execute()
        return state


class ThreatIntelAgent(BaseAgent):
    """Correlates target IP strictly against offline local IOC & AssetContext repositories."""

    def run(self, state: AgentState) -> AgentState:
        norm = state.normalized_alert or {}
        ip = str(norm.get("ip") or state.alert_payload.get("ip") or "0.0.0.0").strip()
        if ip in ("0.0.0.0", "127.0.0.1", "", "unknown"):
            self.log(state.incident_id, f"Local Threat Intel lookup skipped for non-routable/missing IP: {ip}")
            state.threat_intel = {"status": "missing_or_local", "threat_score": 0, "ioc_matched": False, "ip": ip}
            _persist_evidence(
                state.incident_id,
                "THREAT_INTEL",
                "LocalThreatIntelStore",
                state.threat_intel,
                provenance="OfflineIOCStore",
                polarity="MISSING",
                evidence_class="DIRECT_OBSERVATION",
                availability="UNAVAILABLE",
            )
            return state

        self.log(state.incident_id, f"Querying local offline IOC & AssetContext stores for IP: {ip}")
        ioc = threat_intel_store.check_observable(ip)
        asset = asset_context_store.get_asset(ip)

        if asset is not None and not state.asset_criticality:
            state.asset_criticality = asset.criticality.value
        elif asset is not None and asset.is_critical_infrastructure:
            state.asset_criticality = asset.criticality.value

        maint = asset.in_maintenance() if asset else None
        if ioc is not None:
            score = int(round(ioc.confidence * 100))
            state.threat_intel = {
                "status": "matched",
                "ip": ip,
                "ioc_matched": True,
                "source": ioc.source,
                "tags": list(ioc.tags),
                "description": ioc.description,
                "threat_score": score,
                "asset_known": asset is not None,
                "in_maintenance": maint is not None,
            }
            _persist_evidence(
                state.incident_id,
                "THREAT_INTEL",
                ioc.source,
                state.threat_intel,
                provenance=f"LocalIOCStore:{ioc.source}",
                polarity="SUPPORTING",
                evidence_class="DIRECT_OBSERVATION",
            )
            self.log(state.incident_id, f"Offline IOC match ({ioc.source}, score={score}) for {ip}.")
        else:
            is_private = ip.startswith("10.") or ip.startswith("192.168.") or ip.startswith("172.")
            state.threat_intel = {
                "status": "unmatched",
                "ip": ip,
                "ioc_matched": False,
                "scope": "Internal/Private" if is_private else "External",
                "threat_score": 10 if is_private else 35,
                "asset_known": asset is not None,
                "asset_criticality": asset.criticality.value if asset else "UNKNOWN",
                "in_maintenance": maint is not None,
            }
            if maint is not None:
                _persist_evidence(
                    state.incident_id,
                    "MAINTENANCE_WINDOW",
                    "AssetContextStore",
                    maint.to_dict(),
                    provenance="OfflineAssetContextStore",
                    polarity="CONFLICTING",
                    evidence_class="DIRECT_OBSERVATION",
                )
            else:
                _persist_evidence(
                    state.incident_id,
                    "THREAT_INTEL",
                    "OfflineIOCStore",
                    state.threat_intel,
                    provenance="OfflineIOCStore",
                    polarity="CONTEXT",
                    evidence_class="DIRECT_OBSERVATION",
                )
        return state


class CausorAgent(BaseAgent):
    """Performs evidence-separated structured Root Cause Analysis with explicit uncertainty."""

    STAGE_MITRE_MAP = {
        "RECONNAISSANCE": "T1046 (Network Service Discovery) — only when scan evidence present",
        "PORTSCAN": "T1046 (Network Service Discovery)",
        "INITIAL_ACCESS": "T1110 (Brute Force) / T1190 (Exploit Public-Facing Application) — only when auth burst evidence present",
        "BRUTE_FORCE": "T1110 (Brute Force)",
        "BOTNET": "T1071 (Application Layer Protocol) — correlated host C2 telemetry",
        "C2_COMMUNICATION": "T1071 (Application Layer Protocol)",
        "INFILTRATION": "T1021 (Remote Services) / T1041 (Exfiltration Over C2)",
        "LATERAL_MOVEMENT": "T1021 (Remote Services)",
        "DOS": "T1498 (Network Denial of Service)",
        "DDOS": "T1498 (Network Denial of Service)",
        "IMPACT": "T1498 / Resource Exhaustion Indicator",
    }

    def run(self, state: AgentState) -> AgentState:
        assert_execution_fenced(state)
        self.log(state.incident_id, "Synthesizing multi-evidence Root Cause Analysis.")
        norm = state.normalized_alert or {}
        target_ip = str(norm.get("ip") or state.alert_payload.get("ip") or "unknown")
        asset = asset_context_store.get_asset(target_ip)
        supporting: list[str] = []
        conflicting: list[str] = []
        missing: list[str] = []
        alternatives: list[str] = []

        if state.anomalies:
            supporting.append(f"Observed {len(state.anomalies)} anomaly signal(s): {state.anomalies[0].get('metric')}")
        else:
            missing.append("Primary anomaly signal absent")

        if (
            state.normalized_alert
            and str(state.normalized_alert.get("severity", "")).upper() in ("HIGH", "CRITICAL")
            and str(state.normalized_alert.get("source", "unknown")).lower() != "unknown"
        ):
            supporting.append(
                f"Authenticated reactive alert source={state.normalized_alert.get('source')} "
                f"severity={state.normalized_alert.get('severity')}"
            )

        if state.threat_intel and state.threat_intel.get("ioc_matched"):
            supporting.append(f"Local IOC feed hit ({state.threat_intel.get('source')}, tags={state.threat_intel.get('tags')})")
        else:
            missing.append("No corroborating local IOC reputation hit for target")

        if asset and asset.in_maintenance():
            conflicting.append("Target is in an active scheduled maintenance window")
            alternatives.append("Authorized administrative maintenance / stress workload")

        if state.predictive_reasons:
            supporting.extend(state.predictive_reasons[:3])
        if state.top_predictive_features:
            feat_names = [f.get("feature") or f.get("feature_name") for f in state.top_predictive_features[:3]]
            supporting.append(f"World Model state-delta drivers (non-SHAP): {', '.join(str(x) for x in feat_names)}")
        elif state.incident_type == "PREDICTIVE":
            missing.append("280-D top predictive feature attribution vector unavailable")

        # Evidence-based confidence calculation (no blind 0.85 when insufficient)
        base_conf = float(state.confidence_score or 0.0)
        if base_conf <= 0.0:
            if len(supporting) >= 2 and not conflicting:
                base_conf = 0.85
            elif len(supporting) == 1 and state.trajectory_risk_score >= 0.70:
                base_conf = 0.75
            else:
                base_conf = 0.45
        if conflicting:
            base_conf = min(base_conf, 0.40)

        if conflicting:
            diag_status = "MULTIPLE_POSSIBLE_CAUSES"
        elif len(supporting) >= 2 and base_conf >= 0.70:
            diag_status = "SUPPORTED_HYPOTHESIS"
        elif len(supporting) == 1 and base_conf >= 0.60:
            diag_status = "MULTIPLE_POSSIBLE_CAUSES"
            alternatives.append("Benign transient traffic burst or legitimate service surge")
        elif len(supporting) == 0:
            diag_status = "UNDETERMINED"
        else:
            diag_status = "INSUFFICIENT_EVIDENCE"
            alternatives.append("Single-signal fluctuation without independent corroboration")

        mitre = self.STAGE_MITRE_MAP.get(str(state.attack_stage).upper()) if state.anomalies and state.attack_stage != "NORMAL" else None
        description = (
            f"[{diag_status}] {state.attack_stage} hypothesis on {target_ip} "
            f"(risk={state.trajectory_risk_score:.2f}, supporting={len(supporting)}, conflicting={len(conflicting)}, missing={len(missing)})."
        )

        state.confidence_score = min(0.99, max(0.0, float(base_conf)))
        state.diagnosis_status = diag_status
        primary_service = state.anomalies[0].get("source", target_ip) if state.anomalies else target_ip
        state.root_cause = {
            "service": primary_service,
            "affected_host": target_ip,
            "diagnosis_status": diag_status,
            "description": description,
            "confidence": state.confidence_score,
            "possible_threat_category": state.attack_stage,
            "mitre_mapping": mitre,
            "supporting_evidence": supporting,
            "conflicting_evidence": conflicting,
            "missing_evidence": missing,
            "alternative_explanations": alternatives,
            "limitations": "Pre-attack advance forecasting (TTD < 0) not established; passive telemetry residual attribution only.",
        }
        _persist_evidence(
            state.incident_id,
            "RCA_DIAGNOSIS",
            "CausorAgent",
            state.root_cause,
            provenance="CausorAgent",
            polarity="SUPPORTING" if diag_status == "SUPPORTED_HYPOTHESIS" else "CONTEXT",
            evidence_class="HEURISTIC",
        )
        if self.db:
            try:
                self.db.table("root_causes").insert({
                    "incident_id": state.incident_id,
                    "service": state.root_cause["service"],
                    "description": state.root_cause["description"],
                }).execute()
            except Exception:
                pass
        try:
            from dataclasses import asdict as _dc_asdict
            from .cyberheal.experience_intelligence import (
                IncidentExperienceStore,
                classify_experience_environment,
            )
            env_cls = classify_experience_environment(
                execution_mode=getattr(state, "execution_mode", "SIMULATION"),
                historical_replay_mode=bool(getattr(state, "historical_replay_mode", False)),
                is_experimental_model=bool(getattr(state, "is_experimental_model", False)),
                source=str((state.normalized_alert or {}).get("source") or ""),
            )
            exp_store = IncidentExperienceStore()
            matches, r_meta = exp_store.retrieve_similar(
                incident_type=str(state.incident_type or "REACTIVE"),
                attack_stage=str(state.attack_stage or "NORMAL"),
                asset_criticality=str(state.asset_criticality or "MEDIUM"),
                severity=str((state.normalized_alert or {}).get("severity") or "HIGH"),
                risk_score=float(state.trajectory_risk_score or 0.0),
                confidence_score=float(base_conf or 0.5),
                description=description,
                target_environment=env_cls.value,
                top_k=3,
                exclude_incident_id=state.incident_id,
            )
            state.retrieved_similar_incidents = [_dc_asdict(m) for m in matches]
            state.retrieval_latency_ms = float(r_meta.get("latency_ms", 0.0))
        except Exception:
            pass
        return state


class PlannerAgent(BaseAgent):
    """Generates least-disruptive typed ResponseProposal across the 5-action SAFE_MODE taxonomy."""

    def run(self, state: AgentState) -> AgentState:
        assert_execution_fenced(state)
        self.log(state.incident_id, f"Formulating least-disruptive response proposal (Attempt {state.retry_count + 1}).")
        norm = state.normalized_alert or {}
        target_ip = str(norm.get("ip") or state.alert_payload.get("ip") or "unknown").strip()
        metric = str((state.anomalies[0].get("metric") if state.anomalies else "") or "").lower()
        rc_desc = str((state.root_cause or {}).get("description", ""))
        stage = str(state.attack_stage or "").upper()
        conf = float(state.confidence_score or 0.0)
        rejected_alts: list[dict[str, str]] = []

        if state.preferred_action:
            action_upper = str(state.preferred_action).upper()
            rationale = f"Caller/workflow requested specific action policy candidate {action_upper}."
        elif (
            state.is_experimental_model
            or state.ood_detected
            or state.abstention_status
            or str(state.domain_compatibility or "").upper() in ("OOD_DOMAIN_SHIFT", "UNSUPPORTED_DOMAIN")
        ):
            action_upper = "MONITOR_TELEMETRY"
            rationale = (
                "Experimental/OOD/abstained signal cannot authorize disruptive remediation; "
                "defaulting strictly to passive MONITOR_TELEMETRY."
            )
            rejected_alts.append({"action": "BLOCK_IP", "reason": "Prohibited for unpromoted/OOD/abstained predictions"})
            rejected_alts.append({"action": "QUARANTINE_SERVICE", "reason": "Prohibited for unpromoted/OOD predictions"})
        elif state.diagnosis_status in ("INSUFFICIENT_EVIDENCE", "UNDETERMINED") or conf < 0.70 or state.asset_criticality == "UNKNOWN":
            action_upper = "MONITOR_TELEMETRY"
            rationale = "Evidence incomplete or confidence/asset safety uncertain; selecting non-disruptive MONITOR_TELEMETRY."
            rejected_alts.append({"action": "BLOCK_IP", "reason": "Prohibited on low confidence / incomplete evidence"})
            rejected_alts.append({"action": "QUARANTINE_SERVICE", "reason": "Excessive blast radius without strong evidence"})
        elif state.asset_criticality == "CRITICAL":
            action_upper = "RATE_LIMIT_IP" if state.trajectory_risk_score >= 0.75 else "MONITOR_TELEMETRY"
            rationale = "CRITICAL infrastructure protects service uptime; avoiding shutdown/quarantine in favor of throttling/monitoring."
            rejected_alts.append({"action": "QUARANTINE_SERVICE", "reason": "Prohibited on CRITICAL asset"})
            rejected_alts.append({"action": "RESTART_SERVICE", "reason": "Prohibited on CRITICAL asset"})
        elif "service" in metric or "crash" in metric:
            action_upper = "QUARANTINE_SERVICE" if stage in ("INFILTRATION", "LATERAL_MOVEMENT") else "RESTART_SERVICE"
            rationale = f"Service-level anomaly under {stage} -> {action_upper}."
        elif any(tok in metric or tok in rc_desc.upper() or tok in stage for tok in ("TRAFFIC", "DDOS", "DOS", "BRUTE", "FORECAST", "IMPACT", "RECONNAISSANCE", "BOTNET", "INFILTRATION")):
            if state.asset_criticality == "HIGH" and state.action_safety == "RESTRICTED":
                action_upper = "RATE_LIMIT_IP"
                rationale = "HIGH criticality asset with RESTRICTED safety favors reversible RATE_LIMIT_IP over full BLOCK_IP."
                rejected_alts.append({"action": "BLOCK_IP", "reason": "Higher collateral risk on HIGH criticality asset"})
            else:
                action_upper = "BLOCK_IP"
                rationale = f"High-confidence network threat ({stage}, conf={conf:.2f}) supports isolated simulated BLOCK_IP."
                rejected_alts.append({"action": "QUARANTINE_SERVICE", "reason": "Broader service isolation unnecessary"})
        else:
            action_upper = "MONITOR_TELEMETRY"
            rationale = "Defaulting to non-disruptive telemetry collection."

        action_lower = action_upper.lower()
        rb_map = {
            "BLOCK_IP": [{"action": "unblock_ip", "target": target_ip}],
            "RATE_LIMIT_IP": [{"action": "remove_rate_limit", "target": target_ip}],
            "QUARANTINE_SERVICE": [{"action": "unquarantine_service", "target": target_ip}],
            "RESTART_SERVICE": [{"action": "monitor_telemetry", "target": target_ip}],
            "MONITOR_TELEMETRY": [{"action": "monitor_telemetry", "target": target_ip}],
        }
        state.rollback_plan = rb_map.get(action_upper, [])
        plan_item = {
            "action": action_lower,
            "action_type": action_upper,
            "target": target_ip,
            "status": "PENDING",
            "mode": "SAFE_MODE_SIMULATION",
        }
        state.remediation_plan = [plan_item]
        p_hash = compute_proposal_hash(state.remediation_plan)
        state.plan_hash = p_hash
        now = time.time()
        prop_id = f"PROP-{uuid.uuid4().hex[:8].upper()}"

        action_safety_map = {
            "MONITOR_TELEMETRY": "SAFE",
            "RATE_LIMIT_IP": "GUARDED",
            "BLOCK_IP": "GUARDED",
            "QUARANTINE_SERVICE": "RESTRICTED",
            "RESTART_SERVICE": "RESTRICTED",
        }
        resolved_proposal_safety = (
            state.action_safety
            if str(state.action_safety).upper() != "UNKNOWN"
            else (
                "UNKNOWN"
                if state.preferred_action and str(state.preferred_action).upper() not in action_safety_map
                else action_safety_map.get(action_upper, "UNKNOWN")
            )
        )
        if str(state.action_safety).upper() == "UNKNOWN" and not state.preferred_action and action_upper in action_safety_map:
            state.action_safety = resolved_proposal_safety

        proposal_dict = {
            "proposal_id": prop_id,
            "incident_id": state.incident_id,
            "action_type": action_upper,
            "action_safety": resolved_proposal_safety,
            "target_asset": target_ip,
            "supporting_evidence": [e.get("type") for e in state.evidence_items],
            "diagnosis_ref": state.diagnosis_status,
            "objective": f"Mitigate simulated {state.attack_stage} risk on {target_ip}",
            "expected_effect": f"Isolated virtual simulation of {action_upper} on {target_ip}",
            "prerequisites": ["SAFE_MODE=True", "GuardianAuthorization", "HumanApprovalIfRequired"],
            "potential_impact": "Zero live OS disruption (simulation-only); simulated service constraint applied",
            "blast_radius": {"scope": action_upper, "asset_criticality": state.asset_criticality},
            "reversibility": "REVERSIBLE",
            "approval_required": action_upper != "MONITOR_TELEMETRY" or state.asset_criticality in ("HIGH", "CRITICAL"),
            "simulation_params": {"rate_limit_pps": 1000, "hz": 100},
            "verification_criteria": {"min_trr": 0.50, "max_residual_risk": 0.35},
            "rollback_conditions": ["VERIFICATION_FAILED", "SIMULATION_FAILED", "OPERATOR_REQUEST"],
            "selection_rationale": rationale,
            "rejected_alternatives": rejected_alts,
            "proposal_version": state.retry_count + 1,
            "proposal_hash": p_hash,
            "created_ts": now,
            "expires_ts": now + 900.0,
            "proposal_status": "PROPOSED",
        }
        state.response_proposal = proposal_dict
        try:
            from .cyberheal.experience_intelligence import classify_experience_environment
            from .cyberheal.recommendation_registry import RecommendationRegistry, RecommendationStatus
            env_cls = classify_experience_environment(
                execution_mode=getattr(state, "execution_mode", "SIMULATION"),
                historical_replay_mode=bool(getattr(state, "historical_replay_mode", False)),
                is_experimental_model=bool(getattr(state, "is_experimental_model", False)),
            )
            approved_recs = RecommendationRegistry().list_all(
                status=RecommendationStatus.APPROVED.value,
                environment=env_cls.value,
            )
            state.advisory_recommendations = [r.to_dict() for r in approved_recs[:5]]
        except Exception:
            pass

        try:
            from .incident_approval_store import incident_approval_store
            if incident_approval_store.get_incident(state.incident_id) is not None:
                incident_approval_store.db.save_proposal(proposal_dict)
        except Exception:
            pass

        if self.db:
            for p in state.remediation_plan:
                self.db.table("actions").insert({
                    "incident_id": state.incident_id,
                    "action_type": p["action"],
                    "target": p["target"],
                    "status": p["status"],
                }).execute()
        return state


class GuardianAgent(BaseAgent):
    """Authoritative safety & blast-radius policy gate using GuardianSafetyEngine."""

    def __init__(self, name: str = "Guardian", db_client=None) -> None:
        super().__init__(name, db_client)
        self.engine = GuardianSafetyEngine()

    def run(self, state: AgentState) -> AgentState:
        assert_execution_fenced(state)
        self.log(state.incident_id, "Evaluating authoritative Guardian safety & blast-radius checks.")
        prop = state.response_proposal or {}
        plan_first = state.remediation_plan[0] if state.remediation_plan else {}
        action_type = str(prop.get("action_type") or plan_first.get("action") or "MONITOR_TELEMETRY").upper()
        target = str(prop.get("target_asset") or plan_first.get("target") or "unknown")
        prop_id = str(prop.get("proposal_id") or f"PROP-{state.incident_id[:8]}")
        prop_hash = str(prop.get("proposal_hash") or compute_proposal_hash(state.remediation_plan))
        expected_hash = compute_proposal_hash(state.remediation_plan) if state.remediation_plan else prop_hash

        trig_type = (state.trigger_decision or {}).get("decision")
        conflicts = (state.root_cause or {}).get("conflicting_evidence") or []
        effective_safety = str(prop.get("action_safety") or state.action_safety or "UNKNOWN").upper()

        # Real evidence freshness (historical dataset replays retain 0.0 replay age so 2017/2018 timestamps don't false-fail)
        computed_age_s = 0.0
        if not bool(getattr(state, "historical_replay_mode", False)):
            obs_ts_raw = (
                (state.normalized_alert or {}).get("observation_ts")
                or state.alert_payload.get("observation_ts")
                or state.alert_payload.get("timestamp")
            )
            try:
                if obs_ts_raw is not None:
                    obs_ts_f = float(obs_ts_raw)
                    if obs_ts_f > 1_000_000_000.0:
                        computed_age_s = max(0.0, time.time() - obs_ts_f)
            except (TypeError, ValueError):
                pass

        dup_exec = False
        sim_avail = bool(is_safe_mode_enforced()) if str(getattr(state, "execution_mode", "SIMULATION")).upper() != "ISOLATED_LAB" else True
        try:
            from .incident_approval_store import incident_approval_store
            dup_rows = incident_approval_store.db.query_all(
                "SELECT 1 FROM response_executions WHERE incident_id = ? AND simulation_status IN ('COMPLETED_SIMULATED', 'COMPLETED_LAB_ISOLATED') LIMIT 1;",
                (state.incident_id,),
            )
            dup_exec = len(dup_rows) > 0
        except Exception:
            dup_exec = False

        dec: GuardianDecisionRecord = self.engine.evaluate_proposal(
            proposal_id=prop_id,
            incident_id=state.incident_id,
            action_type=action_type,
            target_asset=target,
            proposal_hash=prop_hash,
            expected_hash=expected_hash,
            expires_ts=prop.get("expires_ts"),
            confidence_score=float(state.confidence_score or 0.0),
            evidence_count=max(len(state.anomalies), len(state.evidence_items)),
            evidence_age_s=computed_age_s,
            conflicting_evidence=conflicts,
            asset_criticality=state.asset_criticality,
            action_safety=effective_safety,
            incident_status=state.status,
            duplicate_execution_exists=dup_exec,
            simulation_available=sim_avail,
            trigger_decision_type=trig_type,
            is_experimental_model=bool(getattr(state, "is_experimental_model", False)),
            ood_detected=bool(getattr(state, "ood_detected", False)),
            abstention_status=bool(getattr(state, "abstention_status", False)),
            domain_compatibility=getattr(state, "domain_compatibility", None),
            target_scope=getattr(state, "target_scope", None),
            raw_command_override=getattr(state, "raw_command_override", None),
            execution_mode=str(getattr(state, "execution_mode", "SIMULATION") or "SIMULATION"),
            lab_env_id=getattr(state, "lab_env_id", None),
            authorized_target_id=getattr(state, "authorized_target_id", None),
        )

        state.guardian_decision_record = dec.to_dict()
        state.blast_radius_assessment = dec.blast_radius
        state.guardian_approved = dec.approved_for_pipeline
        state.risk_score = "LOW" if dec.approved_for_pipeline else "HIGH"
        if dec.final_decision == GuardianDecisionType.REQUIRE_HUMAN_APPROVAL:
            state.requires_human_approval = True

        try:
            from .incident_approval_store import incident_approval_store
            if incident_approval_store.get_incident(state.incident_id) is not None:
                incident_approval_store.db.save_guardian_decision(dec.to_dict())
        except Exception:
            pass

        if dec.approved_for_pipeline:
            self.log(state.incident_id, f"Guardian passed -> {dec.final_decision.value}: {dec.explanation}")
        else:
            self.log(state.incident_id, f"Guardian BLOCKED ({dec.final_decision.value}): {dec.blocking_reason}")
        return state


class ExecutorAgent(BaseAgent):
    """Executes authorized defensive actions strictly inside isolated SAFE_MODE simulation."""

    def run(self, state: AgentState) -> AgentState:
        assert_execution_fenced(state)
        is_lab_mode = str(getattr(state, "execution_mode", "SIMULATION") or "SIMULATION").upper() == "ISOLATED_LAB"
        self.log(
            state.incident_id,
            f"Executing approved proposal in {'isolated loopback laboratory' if is_lab_mode else 'SAFE_MODE simulation'} environment.",
        )
        if not is_safe_mode_enforced():
            raise RuntimeError("ExecutorAgent blocked: SAFE_MODE=True is mandatory in Phase 4.2.")

        gdec = state.guardian_decision_record
        if gdec is None:
            if state.guardian_approved:
                gdec = {
                    "approved_for_pipeline": True,
                    "final_decision": "ALLOW_SIMULATION",
                    "approval_required": bool(state.requires_human_approval),
                    "blocking_reason": None,
                }
            elif (
                state.requires_human_approval
                or state.response_proposal is not None
                or state.approval_status in ("PENDING", "REJECTED", "EXPIRED")
            ):
                raise PermissionError("ExecutorAgent refused unapproved execution: GuardianAgent did not authorize execution")
            else:
                # Standalone unit compatibility inside strictly isolated SAFE_MODE sandbox only
                gdec = {
                    "approved_for_pipeline": True,
                    "final_decision": "ALLOW_SIMULATION",
                    "approval_required": False,
                    "blocking_reason": None,
                    "legacy_direct_unit_call": True,
                }
        if not gdec.get("approved_for_pipeline", False):
            raise PermissionError(f"ExecutorAgent refused unapproved execution: {gdec.get('blocking_reason')}")

        approval_dict = None
        if gdec.get("approval_required") or state.requires_human_approval:
            if state.approval_id:
                try:
                    from .incident_approval_store import incident_approval_store
                    rec = incident_approval_store.get_approval(state.approval_id)
                    if rec is not None:
                        approval_dict = rec.to_dict()
                except Exception:
                    approval_dict = None
            if approval_dict is None and state.approval_status == "APPROVED":
                approval_dict = {"id": state.approval_id or "APPROVED", "status": "APPROVED", "plan_hash": state.plan_hash, "is_expired": False}
            elif approval_dict is None and state.approval_status == "AUTO_APPROVED":
                approval_dict = {"id": "AUTO_APPROVED", "status": "APPROVED", "plan_hash": state.plan_hash, "is_expired": False}

        # Get SQLite DB if parent incident already exists in store
        db_ref = None
        try:
            from .incident_approval_store import incident_approval_store
            if incident_approval_store.get_incident(state.incident_id) is not None:
                db_ref = incident_approval_store.db
        except Exception:
            pass

        prop = state.response_proposal or {}
        prop_id = str(prop.get("proposal_id") or f"PROP-{state.incident_id[:8]}")

        for idx, action in enumerate(state.remediation_plan):
            assert_execution_fenced(state)
            act_name = str(action.get("action_type") or action.get("action") or "").upper()
            target = str(action.get("target") or "")
            idem = f"{state.incident_id}:{prop_id}:{act_name}:{target}:r{state.retry_count}:{idx}"

            if is_lab_mode:
                from .cyberheal.lab_executor import LabExecutionRequest, lab_executor_adapter
                eff_target = str(getattr(state, "authorized_target_id", None) or target)
                req = LabExecutionRequest(
                    lab_env_id=str(getattr(state, "lab_env_id", "") or ""),
                    authorized_target_id=eff_target,
                    incident_id=state.incident_id,
                    proposal_id=prop_id,
                    action_type=act_name,
                    plan_hash=str(state.plan_hash or prop.get("proposal_hash") or ""),
                    guardian_decision=gdec,
                    approval_record=approval_dict,
                    expires_at=float(prop.get("expires_ts") or (time.time() + 600.0)),
                    verification_criteria=dict(getattr(state, "verification_criteria", None) or prop.get("verification_criteria") or {}),
                    rollback_instructions={"rollback_plan": list(state.rollback_plan)},
                    idempotency_key=idem,
                    parameters=dict(prop.get("simulation_params") or {}),
                    execution_token=getattr(state, "execution_token", None),
                )
                lab_res = lab_executor_adapter.execute_lab_action(req, db=db_ref)
                action["status"] = "COMPLETED" if lab_res.lab_status == "COMPLETED_LAB_ISOLATED" else lab_res.lab_status
                action["mode"] = "ISOLATED_LAB"
                action["execution_mode"] = "ISOLATED_LAB"
                action["lab_env_id"] = lab_res.lab_env_id
                action["execution_id"] = lab_res.execution_id
                action["simulation_status"] = lab_res.lab_status
                action["state_before"] = lab_res.state_before
                action["state_after"] = lab_res.state_after
                action["before_probes"] = lab_res.before_probes
                action["after_probes"] = lab_res.after_probes
                action["observed_simulation_effect"] = lab_res.observed_effect
                action["error_info"] = lab_res.error_info
                status_for_ledger = lab_res.lab_status
            else:
                sim_res = safe_simulation_env.execute_simulated_response(
                    incident_id=state.incident_id,
                    proposal_id=prop_id,
                    action_type=act_name,
                    target=target,
                    guardian_decision=gdec,
                    approval_record=approval_dict,
                    proposal_hash=state.plan_hash,
                    proposal_expires_ts=prop.get("expires_ts"),
                    idempotency_key=idem,
                    db=db_ref,
                    parameters=prop.get("simulation_params"),
                    simulate_failure=state.simulate_execution_failure,
                )

                action["status"] = "COMPLETED" if sim_res.simulation_status == "COMPLETED_SIMULATED" else sim_res.simulation_status
                action["mode"] = "SAFE_MODE_SIMULATION"
                action["execution_mode"] = "SIMULATION"
                action["execution_id"] = sim_res.execution_id
                action["simulation_status"] = sim_res.simulation_status
                action["state_before"] = sim_res.state_before
                action["state_after"] = sim_res.state_after
                action["observed_simulation_effect"] = sim_res.observed_simulation_effect
                action["error_info"] = sim_res.error_info
                status_for_ledger = sim_res.simulation_status
            state.execution_results.append(dict(action))

            if self.db:
                self.db.table("actions").update({"status": action["status"]}).eq("incident_id", state.incident_id).eq("action_type", action["action"]).execute()

            try:
                event_data = {
                    "incident_id": state.incident_id,
                    "event": "FIX_EXECUTED",
                    "action": act_name,
                    "target": target,
                    "status": status_for_ledger,
                    "mode": "ISOLATED_LAB" if is_lab_mode else "SAFE_MODE_SIMULATION",
                }
                _, block_idx = blockchain_sys.store_event_hash(event_data)
                self.log(state.incident_id, f"[HASH_LEDGER] Anchored {status_for_ledger} in Block #{block_idx}")
            except Exception as exc:
                self.log(state.incident_id, f"Hash ledger error: {exc}")

        return state


class VerifierAgent(BaseAgent):
    """Validates simulation outcome and separates simulation telemetry from historical traffic."""

    def run(self, state: AgentState) -> AgentState:
        assert_execution_fenced(state)
        is_lab_mode = (
            str(getattr(state, "execution_mode", "SIMULATION") or "SIMULATION").upper() == "ISOLATED_LAB"
            or any(act.get("execution_mode") == "ISOLATED_LAB" for act in state.execution_results)
        )
        if is_lab_mode and state.execution_results:
            from .cyberheal.lab_executor import independent_lab_verifier
            last_act = state.execution_results[-1]
            before_m = state.before_metrics or {"risk_score": float(state.trajectory_risk_score or 0.85), "anomaly_rate": 1200.0}
            fallback_act = (state.remediation_plan[0].get("action_type") or state.remediation_plan[0].get("action")) if state.remediation_plan else "MONITOR_TELEMETRY"
            if last_act.get("simulation_status") in ("FAILED_SIMULATED", "FAILED_LAB_ISOLATED", "REJECTED_PREFLIGHT"):
                rep_dict = {
                    "incident_id": state.incident_id,
                    "status": "LAB_VERIFICATION_FAILED",
                    "verification_passed": False,
                    "execution_mode": "ISOLATED_LAB",
                    "threat_reduction_ratio": 0.0,
                    "residual_risk": float(before_m.get("risk_score", 0.85)),
                    "verification_reasons": [f"Lab execution failed prior to verification: {last_act.get('error_info') or last_act.get('simulation_status')}"],
                    "recommended_action": "TRIGGER_RLM",
                    "historical_traffic_separated": True,
                }
            else:
                rep_dict = independent_lab_verifier.verify_lab_outcome(
                    incident_id=state.incident_id,
                    lab_env_id=str(getattr(state, "lab_env_id", None) or last_act.get("lab_env_id") or ""),
                    action_type=str(last_act.get("action_type") or last_act.get("action") or fallback_act),
                    target_id=str(getattr(state, "authorized_target_id", None) or last_act.get("target") or ""),
                    before_probes=dict(last_act.get("before_probes") or {}),
                    before_metrics=before_m,
                    verification_criteria=getattr(state, "verification_criteria", None) or (state.response_proposal or {}).get("verification_criteria"),
                )
            state.verification_passed = bool(rep_dict.get("verification_passed"))
            state.verification_report = rep_dict
            state.after_metrics = rep_dict.get("after_metrics")
            try:
                from .incident_approval_store import incident_approval_store
                if incident_approval_store.get_incident(state.incident_id) is not None:
                    incident_approval_store.db.save_verification_record({
                        "verification_id": f"VER-{uuid.uuid4().hex[:8].upper()}",
                        "incident_id": state.incident_id,
                        "execution_id": last_act.get("execution_id"),
                        "expected_outcome": getattr(state, "verification_criteria", None) or {},
                        "observed_sim_outcome": {"status": rep_dict["status"], "passed": rep_dict["verification_passed"], "execution_mode": "ISOLATED_LAB"},
                        "verification_evidence": rep_dict,
                        "threat_reduction_ratio": rep_dict.get("threat_reduction_ratio", 0.0),
                        "residual_risk": rep_dict.get("residual_risk", 1.0),
                        "verification_status": rep_dict["status"],
                        "remaining_uncertainty": rep_dict.get("remaining_uncertainty", ""),
                        "verified_ts": time.time(),
                    })
            except Exception:
                pass
            self.log(state.incident_id, f"Independent lab verification: {rep_dict['status']} (TRR={rep_dict['threat_reduction_ratio']:.1%})")
            return state

        self.log(state.incident_id, "Verifying isolated simulation outcomes and TRR telemetry.")
        verifier = PostRemediationVerifier()

        has_completed_sim = any(
            act.get("simulation_status") == "COMPLETED_SIMULATED" or act.get("status") == "COMPLETED"
            for act in state.execution_results
        )
        is_sim_env_execution = any(
            "simulation_status" in act or act.get("mode") == "SAFE_MODE_SIMULATION"
            for act in state.execution_results
        )

        if state.execution_results and not has_completed_sim:
            if is_sim_env_execution:
                rep_dict = verifier.verify_simulation(
                    state.incident_id,
                    simulation_results=state.execution_results,
                    before_metrics=state.before_metrics,
                    after_metrics=state.after_metrics,
                    historical_replay_mode=state.historical_replay_mode,
                )
            else:
                rep_dict = {
                    "incident_id": state.incident_id,
                    "status": "NOT_VERIFIED",
                    "verification_passed": False,
                    "threat_reduction_ratio": 0.0,
                    "residual_risk": float((state.before_metrics or {}).get("risk_score", 0.85)),
                    "before_metrics": dict(state.before_metrics or {}),
                    "after_metrics": dict(state.after_metrics or {}),
                    "verification_reasons": [
                        "Remediation execution recorded zero completed actions (failed or blocked)."
                    ],
                    "recommended_action": "TRIGGER_RLM",
                    "historical_traffic_separated": True,
                }
            state.verification_passed = False
            state.verification_report = rep_dict
            try:
                from .incident_approval_store import incident_approval_store
                if incident_approval_store.get_incident(state.incident_id) is not None:
                    exec_id = state.execution_results[-1].get("execution_id") if state.execution_results else None
                    incident_approval_store.db.save_verification_record({
                        "verification_id": f"VER-{uuid.uuid4().hex[:8].upper()}",
                        "incident_id": state.incident_id,
                        "execution_id": exec_id,
                        "expected_outcome": (state.response_proposal or {}).get("verification_criteria", {}),
                        "observed_sim_outcome": {"status": rep_dict["status"], "passed": False},
                        "verification_evidence": rep_dict,
                        "threat_reduction_ratio": float(rep_dict.get("threat_reduction_ratio", 0.0) or 0.0),
                        "residual_risk": float(rep_dict.get("residual_risk", 1.0) or 1.0),
                        "verification_status": rep_dict["status"],
                        "remaining_uncertainty": rep_dict.get("remaining_uncertainty", ""),
                        "verified_ts": time.time(),
                    })
            except Exception:
                pass
            self.log(state.incident_id, f"Verification FAILED: {rep_dict['verification_reasons'][0]}")
            return state

        before_m = state.before_metrics
        if not before_m:
            init_risk = state.trajectory_risk_score if state.trajectory_risk_score > 0 else 0.85
            before_m = {"risk_score": init_risk, "anomaly_rate": 1200.0}
            state.before_metrics = before_m

        if state.after_metrics is not None and not state.after_metrics.get("_simulated", False):
            after_m = state.after_metrics
        else:
            after_m = verifier.simulate_post_remediation_telemetry(before_m, remediation_successful=has_completed_sim)
            after_m["_simulated"] = 1.0
            state.after_metrics = after_m

        if is_sim_env_execution or state.historical_replay_mode or bool(after_m.get("_simulated", False)):
            rep_dict = verifier.verify_simulation(
                state.incident_id,
                simulation_results=state.execution_results,
                before_metrics=before_m,
                after_metrics=after_m,
                historical_replay_mode=state.historical_replay_mode,
            )
        else:
            rep = verifier.verify(state.incident_id, before_m, after_m)
            rep_dict = {
                "incident_id": rep.incident_id,
                "status": rep.status.value,
                "verification_passed": rep.verification_passed,
                "threat_reduction_ratio": rep.threat_reduction_ratio,
                "residual_risk": rep.residual_risk,
                "before_metrics": rep.before_metrics,
                "after_metrics": rep.after_metrics,
                "verification_reasons": rep.verification_reasons,
                "recommended_action": rep.recommended_action,
                "historical_traffic_separated": True,
            }
        state.verification_passed = bool(rep_dict.get("verification_passed"))
        state.verification_report = rep_dict

        try:
            from .incident_approval_store import incident_approval_store
            if incident_approval_store.get_incident(state.incident_id) is not None:
                exec_id = state.execution_results[-1].get("execution_id") if state.execution_results else None
                incident_approval_store.db.save_verification_record({
                    "verification_id": f"VER-{uuid.uuid4().hex[:8].upper()}",
                    "incident_id": state.incident_id,
                    "execution_id": exec_id,
                    "expected_outcome": (state.response_proposal or {}).get("verification_criteria", {}),
                    "observed_sim_outcome": {"status": rep_dict["status"], "passed": rep_dict["verification_passed"]},
                    "verification_evidence": rep_dict,
                    "threat_reduction_ratio": rep_dict.get("threat_reduction_ratio", 0.0),
                    "residual_risk": rep_dict.get("residual_risk", 1.0),
                    "verification_status": rep_dict["status"],
                    "remaining_uncertainty": rep_dict.get("remaining_uncertainty", ""),
                    "verified_ts": time.time(),
                })
        except Exception:
            pass

        self.log(state.incident_id, f"Verification outcome: {rep_dict['status']} (TRR={rep_dict['threat_reduction_ratio']:.1%})")
        return state


class EscalationAgent(BaseAgent):
    """Escalates unverified, blocked, or failed incidents to SOC operators."""

    def run(self, state: AgentState) -> AgentState:
        self.log(state.incident_id, "Escalating incident to human SOC operators.")
        state.status = "ESCALATED"
        state.escalated = True
        if self.db:
            self.db.table("incidents").update({"status": state.status}).eq("id", state.incident_id).execute()
        return state


class ReflectiveLearningAgent(BaseAgent):
    """Captures bounded retry strategies and offline-only RLM records (no auto-retrain)."""

    def run(self, state: AgentState) -> AgentState:
        assert_execution_fenced(state)
        if state.verification_passed:
            return self.run_successful_reflection(state)
        state.retry_count += 1
        self.log(state.incident_id, f"RLM_TRIGGERED | Analyzing non-verified outcome (Attempt {state.retry_count}).")
        omium_tracer.trace_step(
            state.incident_id,
            "RLM_TRIGGERED",
            input_data={"attempt": state.retry_count},
            output_data={"status": "analyzing"},
        )

        try:
            from .rlm_feedback import RLMReflectionEngine, RLMStore
            store = RLMStore()
            record = RLMReflectionEngine.reflect_from_agent_state(state, store=store)
            state.learning_record = record.to_dict()
            state.reflection_result = record.reflection.analysis
            state.learning_recommendation = (
                record.reflection.recommendations[0] if record.reflection.recommendations else "REVIEW_POLICY"
            )
            self._capture_governed_experience(state)
        except Exception as exc:
            logger.warning("RLM learning record generation failed: %s", exc)

        if state.retry_count > state.max_retries:
            self.log(state.incident_id, "RLM_COMPLETED | Max retries exhausted. Escalating.")
            state.status = "ESCALATED_FINAL"
            state.escalated = True
            return state

        reason = "Verification failed after simulated execution."
        if not state.guardian_approved:
            reason = "Response proposal blocked by Guardian policy."

        last_action = state.remediation_plan[0]["action"] if state.remediation_plan else "none"
        new_strategy = "MONITOR_TELEMETRY" if not state.guardian_approved else "ADD_RATE_LIMIT"
        reasoning = {
            "attempt": state.retry_count,
            "reason": reason,
            "new_strategy": new_strategy,
            "analysis": f"Action '{last_action}' did not complete verified containment; offline recommendation: {new_strategy}.",
        }
        state.rlm_history.append(reasoning)
        self.log(state.incident_id, f"RLM_STRATEGY_GENERATED | {reasoning['analysis']}")
        if state.status not in (
            "BLOCKED_BY_GUARDIAN",
            "SIMULATION_FAILED",
            "VERIFICATION_INCONCLUSIVE",
            "REJECTED",
            "ESCALATED",
            "ESCALATED_FINAL",
            "RESOLVED",
        ):
            state.status = "RETRYING"
        return state

    def run_successful_reflection(self, state: AgentState) -> AgentState:
        self.log(state.incident_id, "RLM_CAPTURE | Recording verified simulation lifecycle for offline review.")
        try:
            from .rlm_feedback import RLMReflectionEngine, RLMStore
            store = RLMStore()
            record = RLMReflectionEngine.reflect_from_agent_state(state, store=store)
            state.learning_record = record.to_dict()
            state.reflection_result = record.reflection.analysis
            state.learning_recommendation = (
                record.reflection.recommendations[0] if record.reflection.recommendations else "NO_CHANGE"
            )
            self._capture_governed_experience(state)
        except Exception as exc:
            logger.warning("RLM reflection error: %s", exc)
        return state

    @staticmethod
    def _capture_governed_experience(state: AgentState) -> None:
        from .cyberheal.experience_intelligence import (
            IncidentExperience,
            IncidentExperienceStore,
            classify_experience_environment,
            sanitize_description,
        )
        norm = state.normalized_alert or state.alert_payload or {}
        env_cls = classify_experience_environment(
            execution_mode=getattr(state, "execution_mode", "SIMULATION"),
            historical_replay_mode=bool(getattr(state, "historical_replay_mode", False)),
            is_experimental_model=bool(getattr(state, "is_experimental_model", False)),
            source=str(norm.get("source") or ""),
        )
        v_rep = state.verification_report or {}
        plan0 = state.remediation_plan[0] if state.remediation_plan else {}
        gdec = state.guardian_decision_record or {}
        ex_last = state.execution_results[-1] if state.execution_results else {}
        exp = IncidentExperience(
            experience_id=f"EXP-{uuid.uuid4().hex[:10].upper()}",
            incident_id=state.incident_id,
            incident_type=str(state.incident_type or "REACTIVE"),
            evidence_provenance=str(norm.get("source") or "CyberHealWorkflow"),
            target_host=str(norm.get("ip") or state.authorized_target_id or "unknown"),
            asset_criticality=str(state.asset_criticality or "MEDIUM"),
            attack_stage=str(state.attack_stage or "NORMAL"),
            severity=str(norm.get("severity") or "HIGH"),
            diagnosis_status=str(state.diagnosis_status or "UNDETERMINED"),
            diagnosis_confidence=max(0.0, min(1.0, float(state.confidence_score or 0.0))),
            proposed_response=str(plan0.get("action_type") or plan0.get("action") or "MONITOR_TELEMETRY").upper(),
            guardian_decision=str(gdec.get("final_decision") or ("ALLOW_SIMULATION" if state.guardian_approved else "BLOCKED")),
            human_approval=str(state.approval_status or "NONE"),
            execution_environment=env_cls.value,
            response_outcome=str(state.status or "OPEN"),
            verification_status=str(v_rep.get("status") or ("VERIFIED" if state.verification_passed else "NOT_VERIFIED")),
            verification_evidence={"trr": float(v_rep.get("threat_reduction_ratio", 0.0) or 0.0)},
            residual_risk=max(0.0, min(1.0, float(v_rep.get("residual_risk", 0.5) or 0.5))),
            threat_reduction_ratio=float(v_rep.get("threat_reduction_ratio", 0.0) or 0.0),
            rolled_back=bool(ex_last.get("rolled_back", False)),
            operator_feedback=str(getattr(state, "operator_feedback", None) or state.rejection_reason or "NONE"),
            model_version="production_residual_mlp" if not state.is_experimental_model else "experimental_unpromoted",
            policy_version=str(gdec.get("policy_version") or "4.2.0"),
            timestamp=time.time(),
            learning_eligible=True,
            description_sanitized=sanitize_description(f"{norm.get('title', '')} {(state.root_cause or {}).get('description', '')}"),
        )
        IncidentExperienceStore().record_experience(exp, deduplicate_fingerprint=True)


class ScribeAgent(BaseAgent):
    """Persists final hash-linked audit bundle and closes incident cleanly."""

    def run(self, state: AgentState) -> AgentState:
        self.log(state.incident_id, f"Compiling final evidence bundle (status={state.status}).")
        if state.status in (
            "ESCALATED",
            "ESCALATED_FINAL",
            "REJECTED",
            "BLOCKED_BY_GUARDIAN",
            "SIMULATION_FAILED",
            "VERIFICATION_INCONCLUSIVE",
        ):
            event_name = "INCIDENT_CLOSED_NON_RESOLVED"
        elif state.verification_passed and not state.escalated and state.status in ("RESOLVED", "OPEN", "VERIFYING"):
            state.status = "RESOLVED"
            event_name = "TICKET_RESOLVED"
        else:
            if state.status in ("OPEN", "VERIFYING", "RETRYING") and not state.verification_passed:
                state.status = "ESCALATED"
                state.escalated = True
            event_name = "INCIDENT_ESCALATED"

        if self.db:
            try:
                self.db.table("incidents").update({"status": state.status}).eq("id", state.incident_id).execute()
            except Exception:
                pass

        try:
            _, block_idx = blockchain_sys.store_event_hash({
                "incident_id": state.incident_id,
                "event": event_name,
                "status": state.status,
            })
            self.log(state.incident_id, f"[HASH_LEDGER] Stored {event_name} Hash in Block #{block_idx}")
        except Exception as exc:
            self.log(state.incident_id, f"Hash ledger storage failed: {exc}")
        return state


class ShieldLangGraph:
    """Deterministic multi-agent graph executor with bounded retries & crash checkpointing."""

    def __init__(self, db_client=None):
        self.db = db_client
        self.intake = IntakeAgent("Intake", db_client)
        self.sentinel = SentinelAgent("Sentinel", db_client)
        self.causor = CausorAgent("Causor", db_client)
        self.threat_intel = ThreatIntelAgent("ThreatIntel", db_client)
        self.planner = PlannerAgent("Planner", db_client)
        self.guardian = GuardianAgent("Guardian", db_client)
        self.executor = ExecutorAgent("Executor", db_client)
        self.verifier = VerifierAgent("Verifier", db_client)
        self.escalator = EscalationAgent("Escalator", db_client)
        self.rlm = ReflectiveLearningAgent("RLM", db_client)
        self.scribe = ScribeAgent("Scribe", db_client)

    def save_checkpoint(self, state: AgentState):
        try:
            import os as _os
            from pathlib import Path as _Path
            ckpt_path = _os.getenv("TRINETRA_PIPELINE_STATE_PATH", "").strip() or "pipeline_state.json"
            _Path(ckpt_path).parent.mkdir(parents=True, exist_ok=True)
            payload_str = state.model_dump_json() if hasattr(state, "model_dump_json") else state.json()
            with open(ckpt_path, "w", encoding="utf-8") as f:
                f.write(payload_str)
        except Exception as exc:
            logger.error(f"Failed to save checkpoint: {exc}")

    async def execute_workflow(self, initial_state: AgentState) -> AgentState:
        state = initial_state
        terminal_statuses = {
            "RESOLVED",
            "RESOLVED_SIMULATED",
            "REJECTED",
            "REJECTED_BY_HUMAN",
            "BLOCKED_BY_GUARDIAN",
            "ROLLED_BACK_SIMULATED",
            "CLOSED_WITH_LIMITATIONS",
            "SUPPRESSED",
            "ESCALATED",
            "ESCALATED_FINAL",
        }
        if state.current_step in ("COMPLETED", "PENDING_APPROVAL") or str(state.status) in terminal_statuses:
            logger.info(
                f"Skipping workflow execution for {state.incident_id}: already in status={state.status}, step={state.current_step}."
            )
            return state

        if state.current_step == "INTAKE":
            state = self.intake.run(state)
            state.current_step = "DETECTION"
            self.save_checkpoint(state)
            await asyncio.sleep(0.05)

        while state.retry_count <= state.max_retries:
            made_progress = False
            if state.current_step == "DETECTION":
                made_progress = True
                state = self.sentinel.run(state)
                state = self.threat_intel.run(state)
                state = self.causor.run(state)
                state.current_step = "PLANNING"
                self.save_checkpoint(state)
                await asyncio.sleep(0.05)

            if state.current_step == "PLANNING":
                made_progress = True
                state = self.planner.run(state)
                state = self.guardian.run(state)
                if not state.guardian_approved:
                    state = self.rlm.run(state)
                    self.save_checkpoint(state)
                    if state.status == "RETRYING":
                        continue
                    break
                if state.requires_human_approval and state.approval_status not in ("APPROVED", "AUTO_APPROVED"):
                    # Direct graph AUTO_TRIGGER allows safe execution only when caller didn't flag HUMAN_REVIEW
                    if (state.trigger_decision or {}).get("decision") == "AUTO_TRIGGER":
                        state.approval_status = "AUTO_APPROVED"
                    else:
                        state.status = "PENDING_APPROVAL"
                        state.current_step = "PENDING_APPROVAL"
                        return state
                state.current_step = "EXECUTION"
                self.save_checkpoint(state)
                await asyncio.sleep(0.05)

            if state.current_step == "EXECUTION":
                made_progress = True
                state = self.executor.run(state)
                state.current_step = "VERIFICATION"
                self.save_checkpoint(state)
                await asyncio.sleep(0.05)

            if state.current_step == "VERIFICATION":
                made_progress = True
                state = self.verifier.run(state)
                if state.verification_passed:
                    break
                state = self.rlm.run(state)
                self.save_checkpoint(state)
                if state.status != "RETRYING":
                    break
                state.current_step = "DETECTION"
                continue

            if not made_progress:
                logger.warning(
                    f"Exiting workflow loop for {state.incident_id}: unhandled step='{state.current_step}'."
                )
                break

        if state.status == "ESCALATED_FINAL":
            state = self.scribe.run(state)
            self.save_checkpoint(state)
            return state

        if not state.verification_passed and not state.escalated:
            state = self.escalator.run(state)

        if state.verification_passed:
            state = self.rlm.run_successful_reflection(state)

        state = self.scribe.run(state)
        state.current_step = "COMPLETED"
        self.save_checkpoint(state)
        return state
