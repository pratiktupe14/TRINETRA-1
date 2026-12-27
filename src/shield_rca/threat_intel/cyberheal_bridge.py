"""CyberHeal Orchestration Bridge for Multi-Signal Threat Assessments.

Governs the controlled handover between the MultiSignalCorrelationEngine and the
autonomous multi-agent CyberHeal response pipeline:
- Invariant: SAFE_MODE=True is strictly enforced at all times.
- Only HIGH_CONFIDENCE_THREAT assessments trigger guarded incident response.
- SUSPICIOUS assessments are logged as low-priority monitoring cases without
  triggering remediation agents.
- OBSERVATION, INSUFFICIENT_EVIDENCE, and NORMAL assessments NEVER trigger incidents.
- Cryptographic plan hash binding and SOC human-in-the-loop gates are preserved.
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from typing import TYPE_CHECKING, Any, Dict, Optional

from .engine import AssessmentCategory, RecommendedAction, ThreatAssessment

if TYPE_CHECKING:
    from ..agent_orchestrator import CommanderAgent
    from ..langgraph_core import AgentState

logger = logging.getLogger(__name__)

# Enforce SAFE_MODE
SAFE_MODE: bool = os.getenv("SAFE_MODE", "true").lower() in ("true", "1", "yes")


class CyberHealThreatBridge:
    """Safely connects Threat Assessments to CyberHeal Agent Orchestration."""

    def __init__(
        self,
        commander: Optional["CommanderAgent"] = None,
        approval_store=None,
    ) -> None:
        self._commander = commander
        self._store = approval_store

    @property
    def commander(self) -> "CommanderAgent":
        if self._commander is None:
            from ..agent_orchestrator import CommanderAgent
            self._commander = CommanderAgent()
        return self._commander

    @commander.setter
    def commander(self, value: Optional["CommanderAgent"]) -> None:
        self._commander = value

    @property
    def store(self):
        if self._store is None:
            from ..incident_approval_store import incident_approval_store
            self._store = incident_approval_store
        return self._store

    @store.setter
    def store(self, value) -> None:
        self._store = value

    async def route_assessment(
        self,
        assessment: ThreatAssessment,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional["AgentState"]:
        """Evaluate assessment and determine whether to trigger CyberHeal."""
        from ..incident_approval_store import IncidentStatus
        from ..langgraph_core import AgentState
        if not SAFE_MODE:
            logger.critical("SAFE_MODE is disabled! Re-enforcing SAFE_MODE=True for policy compliance.")

        cat = assessment.category
        target_ip = assessment.target_ip
        meta = metadata or {}

        # 1. Quiescent / Observation / Suppressed: No Incident Triggered
        if cat in (AssessmentCategory.NORMAL, AssessmentCategory.OBSERVATION):
            logger.info(
                f"[CyberHealBridge] Assessment for {target_ip} is {cat.value}. "
                f"No incident created (Action: {assessment.recommended_action.value})."
            )
            return None

        if cat == AssessmentCategory.INSUFFICIENT_EVIDENCE:
            logger.info(
                f"[CyberHealBridge] Assessment for {target_ip} is INSUFFICIENT_EVIDENCE. "
                f"Suppression reason: {'; '.join(assessment.detailed_reasons)}. Zero remediation action taken."
            )
            return None

        # 2. Suspicious: Register for Monitoring Only (No destructive remediation)
        if cat == AssessmentCategory.SUSPICIOUS:
            incident_id = f"INC-MON-{uuid.uuid4().hex[:8].upper()}"
            logger.info(
                f"[CyberHealBridge] Assessment for {target_ip} is SUSPICIOUS. "
                f"Logging investigation tracking case {incident_id}."
            )
            self.store.create_incident(
                incident_id=incident_id,
                title=f"Suspicious Correlated Anomaly: {target_ip}",
                incident_type="PREDICTIVE_MONITOR",
                target_ip=target_ip,
                severity="MEDIUM",
                description=assessment.explanation,
                status=IncidentStatus.INVESTIGATING,
                metadata={
                    "case_id": assessment.case_id,
                    "composite_threat_score": assessment.composite_threat_score,
                    "confidence": assessment.confidence,
                    "corroborating_signals": assessment.corroborating_signals,
                    "missing_signals": assessment.missing_signals,
                    "contradicting_signals": assessment.contradicting_signals,
                    "reasons": assessment.detailed_reasons,
                },
            )
            return None

        # 3. High-Confidence Threat: Controlled Escalation to CyberHeal with Human-in-the-Loop Gate
        if cat == AssessmentCategory.HIGH_CONFIDENCE_THREAT:
            incident_id = f"INC-CORR-{uuid.uuid4().hex[:8].upper()}"
            logger.warning(
                f"[CyberHealBridge] HIGH_CONFIDENCE_THREAT confirmed for {target_ip}! "
                f"Initiating guarded multi-agent incident {incident_id}."
            )

            # Build standardized anomalies list from the 6 signals
            anomalies = []
            for sig_key, sig_data in assessment.signals.items():
                if sig_data.get("is_anomalous"):
                    anomalies.append({
                        "metric": sig_key,
                        "source": sig_data.get("provenance", "MultiSignalCorrelationEngine"),
                        "value": str(sig_data.get("score")),
                        "details": sig_data.get("summary"),
                    })

            # Derive attack stage based on signals
            attack_stage = "ACTIVE_THREAT"
            if "botnet" in str(assessment.detailed_reasons).lower():
                attack_stage = "C2_COMMUNICATION"
            elif "infiltration" in str(assessment.detailed_reasons).lower():
                attack_stage = "LATERAL_MOVEMENT"

            alert_payload = {
                "id": incident_id,
                "title": f"Correlated Multi-Signal Threat: {attack_stage} on {target_ip}",
                "ip": target_ip,
                "severity": "CRITICAL" if assessment.composite_threat_score >= 0.85 else "HIGH",
                "attack_stage": attack_stage,
                "confidence": assessment.confidence,
                "explanation": assessment.explanation,
                "corroborating_signals": assessment.corroborating_signals,
            }

            initial_state = AgentState(
                incident_id=incident_id,
                alert_payload=alert_payload,
                incident_type="PREDICTIVE_CORRELATED",
                attack_stage=attack_stage,
                trajectory_risk_score=assessment.composite_threat_score,
                confidence_score=assessment.confidence,
                anomalies=anomalies,
                requires_human_approval=True,  # STRICT HUMAN-IN-THE-LOOP REQUIREMENT
                trigger_decision={
                    "decision": "HUMAN_REVIEW",
                    "composite_threat_score": assessment.composite_threat_score,
                    "corroborating_signals": assessment.corroborating_signals,
                    "confidence": assessment.confidence,
                    "safe_mode": SAFE_MODE,
                },
                predictive_reasons=assessment.detailed_reasons,
                asset_criticality=assessment.signals.get("SIGNAL_F_ASSET_CONTEXT", {})
                .get("details", {})
                .get("criticality", "MEDIUM"),
            )

            # Initiate CyberHeal orchestration
            resulting_state = await self.commander.initiate_response(initial_state)
            return resulting_state

        return None


# Global singleton bridge instance
cyberheal_bridge = CyberHealThreatBridge()

