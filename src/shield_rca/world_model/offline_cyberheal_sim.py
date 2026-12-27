"""Isolated Offline Risk-to-CyberHeal Decision Simulation Harness (Phase 6.4).

Exercises the end-to-end decision chain strictly against a temporary SQLite DB
and an isolated `SafeSimulationEnvironment` (`SAFE_MODE=True`):
  1. RiskIntelligenceOutput + AlertPolicy evaluation
  2. Incident deduplication & creation (`compute_dedup_key`, `find_active_by_dedup_key`)
  3. Diagnosis handoff & deterministic XAI summary preservation
  4. Dry-run remediation & rollback planning (`RemediationPolicyEngine`)
  5. Authoritative Guardian safety evaluation (`GuardianSafetyEngine`)
  6. Human approval / rejection / expiry / tampering checks
  7. Isolated SAFE_MODE simulated execution (`SafeSimulationEnvironment`)
  8. Post-remediation verification (`PostRemediationVerifier`)
  9. Simulated rollback execution on verification failure
 10. SHA-256 hash-chained audit provenance verification (`verify_audit_chain`)

SAFETY INVARIANT: Refuses to run against the live operational `cyberheal.db`.
"""

from __future__ import annotations

import hashlib
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from ..cyberheal.guardian_engine import (
    GuardianDecisionType,
    GuardianSafetyEngine,
    is_safe_mode_enforced,
)
from ..cyberheal.simulation_env import SafeSimulationEnvironment
from ..cyberheal_db import CyberHealDatabase, canonical_json, compute_dedup_key
from ..post_verification import PostRemediationVerifier, VerificationPolicy
from ..safe_remediation import RemediationActionType, RemediationPolicyEngine
from ..threat_intel.asset_store import AssetContextStore, AssetCriticality, AssetRecord, AssetRole
from .alert_policy import AlertLevel
from .risk_intelligence import RiskIntelligenceOutput


def _assert_isolated_db_path(db_path: Path) -> None:
    norm = str(db_path.resolve()).replace("\\", "/")
    if norm.endswith("/artifacts/incidents/cyberheal.db"):
        raise PermissionError(f"ISOLATION VIOLATION: Refusing to run simulation against operational DB: {db_path}")


@dataclass
class OfflineSimScenarioResult:
    scenario_name: str
    incident_id: str
    dedup_reused: bool
    alert_level: str
    abstained: bool
    guardian_decision: str
    human_approval_status: str
    simulation_status: str
    verification_status: str
    rollback_status: str | None
    audit_chain_valid: bool
    audit_event_count: int
    safe_mode_enforced: bool
    blocking_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class OfflineCyberHealSimHarness:
    """Strictly isolated temp-DB CyberHeal simulation harness for Phase 6.4 validation."""

    def __init__(self, temp_db_path: Path, asset_store: AssetContextStore | None = None) -> None:
        _assert_isolated_db_path(temp_db_path)
        if not is_safe_mode_enforced():
            raise RuntimeError("SAFE_MODE=True must remain enforced at all times.")
        self.db_path = Path(temp_db_path)
        self.db = CyberHealDatabase(self.db_path)
        self.asset_store = asset_store or self._build_default_sim_assets()
        self.guardian = GuardianSafetyEngine(asset_store=self.asset_store)
        self.sim_env = SafeSimulationEnvironment()
        self.policy_engine = RemediationPolicyEngine()
        self.verifier = PostRemediationVerifier(VerificationPolicy())

    @staticmethod
    def _build_default_sim_assets() -> AssetContextStore:
        store = AssetContextStore()
        store.register_asset(
            AssetRecord(
                ip="10.20.30.40",
                hostname="sim-app-edge-01",
                criticality=AssetCriticality.MEDIUM,
                role=AssetRole.WEB_SERVER,
                is_critical_infrastructure=False,
            )
        )
        store.register_asset(
            AssetRecord(
                ip="10.20.0.10",
                hostname="sim-core-dc-01",
                criticality=AssetCriticality.CRITICAL,
                role=AssetRole.DOMAIN_CONTROLLER,
                is_critical_infrastructure=True,
            )
        )
        return store

    def run_scenario(
        self,
        *,
        scenario_name: str,
        risk_out: RiskIntelligenceOutput,
        target_ip: str = "10.20.30.40",
        proposed_action: RemediationActionType = RemediationActionType.RATE_LIMIT_IP,
        human_decision: str = "APPROVED",
        tamper_hash_after_approval: bool = False,
        expire_proposal: bool = False,
        post_risk_after: float = 0.12,
        trigger_rollback_on_fail: bool = True,
        replay_session: str = "sim_phase6_4",
        observation_ts: float | None = None,
    ) -> OfflineSimScenarioResult:
        if not is_safe_mode_enforced():
            raise RuntimeError("SAFE_MODE invariant violated!")

        wall_now = time.time()
        now = float(observation_ts if observation_ts is not None else wall_now)
        dedup_key = compute_dedup_key(
            target_ip,
            "PREDICTIVE_RISK",
            "CANDIDATE_F_SIM",
            replay_session=replay_session,
            observation_ts=now,
        )
        existing = self.db.find_active_by_dedup_key(dedup_key)
        dedup_reused = existing is not None
        inc_id = existing["id"] if existing is not None else f"INC-SIM-{uuid.uuid4().hex[:8].upper()}"

        # Check abstention / insufficient evidence / normal before response planning
        if risk_out.abstention_status or risk_out.recommended_alert_level in (
            AlertLevel.NORMAL.value,
            AlertLevel.OBSERVE.value,
            AlertLevel.INSUFFICIENT_EVIDENCE.value,
        ):
            status = "CLOSED_WITH_LIMITATIONS" if risk_out.abstention_status else "MONITORED_QUIESCENT"
            self.db.upsert_incident(
                {
                    "id": inc_id,
                    "title": f"Offline Sim {scenario_name} ({risk_out.recommended_alert_level})",
                    "detection_ts": now,
                    "affected_host": target_ip,
                    "source_ip": target_ip,
                    "incident_type": "PREDICTIVE",
                    "threat_classification": "UNKNOWN_RESEARCH_SIGNAL",
                    "severity": "LOW" if not risk_out.abstention_status else "MEDIUM",
                    "risk_score": risk_out.operational_risk,
                    "predicted_stage": risk_out.recommended_alert_level,
                    "status": status,
                    "evidence_summary": risk_out.to_dict(),
                    "model_provenance": {"candidate": "Candidate_F_Research_Only", "promoted": False},
                    "final_outcome": status,
                },
                dedup_key=dedup_key,
                source_session=replay_session,
            )
            self.db.append_audit_event(
                inc_id,
                "RISK_INTELLIGENCE_SUPPRESSED_OR_ABSTAINED",
                "OfflineCyberHealSimHarness",
                {"scenario": scenario_name, "alert": risk_out.recommended_alert_level, "abstain": risk_out.abstention_status},
                event_ts=now,
            )
            chain = self.db.verify_audit_chain()
            return OfflineSimScenarioResult(
                scenario_name=scenario_name,
                incident_id=inc_id,
                dedup_reused=dedup_reused,
                alert_level=risk_out.recommended_alert_level,
                abstained=risk_out.abstention_status,
                guardian_decision="NOT_INVOKED_NON_ACTIONABLE",
                human_approval_status="NOT_REQUIRED",
                simulation_status="NOT_EXECUTED",
                verification_status="NOT_APPLICABLE",
                rollback_status=None,
                audit_chain_valid=bool(chain["chain_valid"]),
                audit_event_count=int(chain["total_events"]),
                safe_mode_enforced=True,
                blocking_reason="; ".join(risk_out.explanation.abstention_reasons) or None,
            )

        # Create/update incident + diagnosis handoff
        self.db.upsert_incident(
            {
                "id": inc_id,
                "title": f"Offline Sim {scenario_name} on {target_ip}",
                "detection_ts": now,
                "affected_host": target_ip,
                "source_ip": target_ip,
                "incident_type": "PREDICTIVE",
                "threat_classification": "PREDICTED_NETWORK_THREAT",
                "severity": "HIGH" if risk_out.operational_risk >= 0.65 else "MEDIUM",
                "risk_score": risk_out.operational_risk,
                "predicted_stage": risk_out.recommended_alert_level,
                "status": "DIAGNOSED_AWAITING_PLAN",
                "evidence_summary": risk_out.to_dict(),
                "model_provenance": {"candidate": "Candidate_F_Research_Only", "promoted": False},
                "root_causes": risk_out.explanation.contributing_feature_groups[:3],
            },
            dedup_key=dedup_key,
            source_session=replay_session,
        )
        self.db.append_audit_event(inc_id, "DIAGNOSIS_HANDOFF_RECORDED", "RiskIntelligenceEngine", {"risk": risk_out.operational_risk}, event_ts=now)

        # Build dry-run plan + rollback plan
        asset = self.asset_store.get_asset(target_ip)
        crit = asset.criticality if asset else AssetCriticality.UNKNOWN
        rem_action = self.policy_engine.create_remediation_action(
            proposed_action,
            target_ip,
            asset_criticality=crit,
            parameters={"rate_limit_pps": 500} if proposed_action == RemediationActionType.RATE_LIMIT_IP else {},
        )
        prop_id = f"PROP-{uuid.uuid4().hex[:8].upper()}"
        prop_payload = {
            "proposal_id": prop_id,
            "incident_id": inc_id,
            "action_type": rem_action.action_type.value,
            "target_asset": target_ip,
            "parameters": rem_action.parameters,
            "rollback": rem_action.rollback.to_dict(),
        }
        prop_hash = hashlib.sha256(canonical_json(prop_payload).encode("utf-8")).hexdigest()
        expires_ts = wall_now - 60.0 if expire_proposal else wall_now + 900.0
        self.db.save_proposal({**prop_payload, "proposal_hash": prop_hash, "created_ts": wall_now, "expires_ts": expires_ts, "proposal_status": "PROPOSED"})

        # Authoritative Guardian check
        expected_hash = (prop_hash[::-1] if tamper_hash_after_approval else prop_hash)
        gdec = self.guardian.evaluate_proposal(
            proposal_id=prop_id,
            incident_id=inc_id,
            action_type=rem_action.action_type.value,
            target_asset=target_ip,
            proposal_hash=prop_hash,
            expected_hash=expected_hash,
            expires_ts=expires_ts,
            confidence_score=max(risk_out.current_threat_prob, risk_out.future_attack_prob, risk_out.evidence_reliability),
            evidence_count=len(risk_out.explanation.contributing_models),
            evidence_age_s=5.0,
            asset_criticality=crit.value,
            action_safety=rem_action.safety_classification.value,
            incident_status="RESPONSE_PLANNED",
            trigger_decision_type="HUMAN_REVIEW",
        )
        self.db.save_guardian_decision(gdec.to_dict())
        self.db.append_audit_event(inc_id, "GUARDIAN_EVALUATION", "GuardianSafetyEngine", {"decision": gdec.final_decision.value, "reason": gdec.blocking_reason}, event_ts=now)

        if not gdec.approved_for_pipeline:
            self.db.upsert_incident(
                {
                    "id": inc_id,
                    "title": f"Offline Sim {scenario_name} Blocked by Guardian",
                    "detection_ts": now,
                    "affected_host": target_ip,
                    "source_ip": target_ip,
                    "status": "BLOCKED_BY_GUARDIAN",
                    "risk_score": risk_out.operational_risk,
                    "final_outcome": gdec.final_decision.value,
                },
                dedup_key=dedup_key,
                source_session=replay_session,
            )
            chain = self.db.verify_audit_chain()
            return OfflineSimScenarioResult(
                scenario_name=scenario_name,
                incident_id=inc_id,
                dedup_reused=dedup_reused,
                alert_level=risk_out.recommended_alert_level,
                abstained=False,
                guardian_decision=gdec.final_decision.value,
                human_approval_status="BLOCKED_BEFORE_APPROVAL",
                simulation_status="BLOCKED_BY_GUARDIAN",
                verification_status="NOT_APPLICABLE",
                rollback_status=None,
                audit_chain_valid=bool(chain["chain_valid"]),
                audit_event_count=int(chain["total_events"]),
                safe_mode_enforced=True,
                blocking_reason=gdec.blocking_reason,
            )

        # Human approval gate
        appr_id = f"APPR-{uuid.uuid4().hex[:8].upper()}"
        appr_rec = {
            "id": appr_id,
            "proposal_id": prop_id,
            "incident_id": inc_id,
            "plan_version": 1,
            "plan_hash": prop_hash,
            "target_ip": target_ip,
            "proposed_actions": [rem_action.to_dict()],
            "rollback_plan": [rem_action.rollback.to_dict()],
            "guardian_assessment": gdec.to_dict(),
            "status": human_decision,
            "is_expired": False,
            "decided_by": "offline_soc_operator",
            "decided_at": now,
            "expires_at": expires_ts,
        }
        self.db.upsert_approval(appr_rec)
        self.db.append_audit_event(inc_id, f"HUMAN_APPROVAL_{human_decision}", "HumanOperator", {"approval_id": appr_id}, event_ts=now)

        if human_decision != "APPROVED":
            self.db.upsert_incident(
                {
                    "id": inc_id,
                    "title": f"Offline Sim {scenario_name} Rejected by Human",
                    "detection_ts": now,
                    "affected_host": target_ip,
                    "source_ip": target_ip,
                    "status": "REJECTED_BY_HUMAN",
                    "approval_id": appr_id,
                    "risk_score": risk_out.operational_risk,
                    "final_outcome": human_decision,
                },
                dedup_key=dedup_key,
                source_session=replay_session,
            )
            chain = self.db.verify_audit_chain()
            return OfflineSimScenarioResult(
                scenario_name=scenario_name,
                incident_id=inc_id,
                dedup_reused=dedup_reused,
                alert_level=risk_out.recommended_alert_level,
                abstained=False,
                guardian_decision=gdec.final_decision.value,
                human_approval_status=human_decision,
                simulation_status="REJECTED_BY_HUMAN",
                verification_status="NOT_APPLICABLE",
                rollback_status=None,
                audit_chain_valid=bool(chain["chain_valid"]),
                audit_event_count=int(chain["total_events"]),
                safe_mode_enforced=True,
                blocking_reason=f"Operator decision: {human_decision}",
            )

        # Isolated SAFE_MODE simulation execution
        sim_res = self.sim_env.execute_simulated_response(
            incident_id=inc_id,
            proposal_id=prop_id,
            action_type=rem_action.action_type.value,
            target=target_ip,
            guardian_decision=gdec,
            approval_record=appr_rec,
            proposal_hash=prop_hash,
            proposal_expires_ts=expires_ts,
            db=self.db,
            parameters=rem_action.parameters,
        )
        self.db.append_audit_event(inc_id, "SIMULATED_EXECUTION_COMPLETED", "SafeSimulationEnvironment", {"execution_id": sim_res.execution_id, "status": sim_res.simulation_status}, event_ts=now)

        # Post-remediation verification
        ver = self.verifier.verify(
            inc_id,
            before_metrics={"risk_score": max(0.5, risk_out.operational_risk)},
            after_metrics={"risk_score": post_risk_after},
        )
        self.db.save_verification_record({
            "verification_id": f"VER-{uuid.uuid4().hex[:8].upper()}",
            "incident_id": inc_id,
            "execution_id": sim_res.execution_id,
            "expected_outcome": {"minimum_trr": 0.50, "maximum_residual_risk": 0.35},
            "observed_sim_outcome": {"status": ver.status.value, "recommended_action": ver.recommended_action},
            "verification_evidence": {"reasons": ver.verification_reasons},
            "threat_reduction_ratio": ver.threat_reduction_ratio,
            "residual_risk": ver.residual_risk,
            "verification_status": ver.status.value,
            "remaining_uncertainty": f"model_uncertainty={risk_out.uncertainty:.4f}",
            "verified_ts": time.time(),
        })
        self.db.append_audit_event(inc_id, "POST_VERIFICATION", "PostRemediationVerifier", {"passed": ver.verification_passed, "trr": ver.threat_reduction_ratio}, event_ts=now)

        rollback_status: str | None = None
        final_status = "RESOLVED_SIMULATED"
        if not ver.verification_passed and trigger_rollback_on_fail:
            rb = self.sim_env.execute_simulated_rollback(
                sim_res.execution_id,
                reason="Post-remediation verification failed; executing isolated simulated rollback",
                actor="OfflineCyberHealSimHarness",
                db=self.db,
            )
            rollback_status = rb.get("rollback_status", "ROLLED_BACK_SIMULATED")
            final_status = "ROLLED_BACK_SIMULATED"
            self.db.append_audit_event(inc_id, "SIMULATED_ROLLBACK", "SafeSimulationEnvironment", {"rollback_status": rollback_status}, event_ts=now)

        self.db.upsert_incident(
            {
                "id": inc_id,
                "title": f"Offline Sim {scenario_name} ({final_status})",
                "detection_ts": now,
                "affected_host": target_ip,
                "source_ip": target_ip,
                "status": final_status,
                "approval_id": appr_id,
                "risk_score": post_risk_after,
                "final_outcome": final_status,
            },
            dedup_key=dedup_key,
            source_session=replay_session,
        )
        chain = self.db.verify_audit_chain()
        return OfflineSimScenarioResult(
            scenario_name=scenario_name,
            incident_id=inc_id,
            dedup_reused=dedup_reused,
            alert_level=risk_out.recommended_alert_level,
            abstained=False,
            guardian_decision=gdec.final_decision.value,
            human_approval_status=human_decision,
            simulation_status=sim_res.simulation_status,
            verification_status=ver.status.value,
            rollback_status=rollback_status,
            audit_chain_valid=bool(chain["chain_valid"]),
            audit_event_count=int(chain["total_events"]),
            safe_mode_enforced=True,
        )
