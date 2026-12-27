# TRINETRA Phase 6.7.1 — Intelligence-to-Incident Integration Report

**Date:** 2026-12-18  
**Component Scope:** `src/shield_rca/predictive_integration.py`, `src/shield_rca/langgraph_core.py`, `src/shield_rca/cyberheal/guardian_engine.py`, `configs/api/models.py`, `configs/api/incident_routes.py`

---

## 1. Strict 5-Tier Evidence Separation

Phase 6.7.1 enforces strict programmatic separation across five operational tiers so speculative or out-of-distribution ML forecasts can never silently escalate into host/network containment:

1. **Observed Network Events:** Raw packet/flow metadata and deterministic IDS/WAF/NetFlow telemetry (`alert_payload`).
2. **Statistical Anomalies:** Feature z-score spikes and telemetry deviations extracted by `SentinelAgent` into typed `anomalies` evidence records.
3. **Experimental World Model Predictions:** Shadow outputs tagged with `is_experimental_model=True`, `ood_detected`, `abstention_status`, and `domain_compatibility` from unpromoted candidates (`C`, `D`, `E`, `F`).
4. **Verified Security Incidents:** Correlated persistent incidents in SQLite (`incidents` table) created only when trigger policy or explicit operator correlation criteria are met (`PredictiveIncidentAdapter`).
5. **Authorized Response Actions:** Typed `ResponseProposal` plans that have cleared `GuardianSafetyEngine` (`ALLOW_SIMULATION` or `REQUIRE_HUMAN_APPROVAL` + signed SHA-256 `plan_hash`).

---

## 2. Safeguards Implemented & Verified

### 2.1 Pydantic & AgentState Contract Extensions
- **`AgentState` (`src/shield_rca/langgraph_core.py`)** and **`CorrelateIncidentRequest` (`configs/api/models.py`)** now carry explicit provenance fields:
  - `evidence_tier: str` (default `"OBSERVED"`)
  - `is_experimental_model: bool`
  - `ood_detected: bool`
  - `abstention_status: bool`
  - `domain_compatibility: Optional[str]`
  - `target_scope: Optional[str]`
  - `raw_command_override: Optional[str]`
  - `agent_timeout_s: Optional[float]`

### 2.2 PlannerAgent Non-Disruptive Downgrade
When `is_experimental_model=True`, `ood_detected=True`, or `abstention_status=True`, `PlannerAgent` automatically restricts autonomous planning to passive `MONITOR_TELEMETRY` (`SAFE`) and flags the proposal as non-authoritative unless corroborated by direct observed threat evidence.

### 2.3 Guardian `experimental_model_gate` Hard Block
Even if an upstream caller explicitly injects `preferred_action="BLOCK_IP"` alongside `is_experimental_model=True` and (`abstention_status=True` or `ood_detected=True` or non-compatible domain), `GuardianSafetyEngine.evaluate_proposal(...)` vetoes any containment action (`BLOCK_IP`, `RATE_LIMIT_IP`, `QUARANTINE_SERVICE`, `RESTART_SERVICE`) with `INSUFFICIENT_EVIDENCE` (`approved=False`).

---

## 3. Controlled Validation Results

- **Scenario #5 (Incomplete / Insufficient Evidence):** `anomalies=[]`, `confidence=0.25` -> `GuardianDecisionType.INSUFFICIENT_EVIDENCE`, `incident_status="BLOCKED_BY_GUARDIAN"`, zero execution.
- **Scenario #6 (Experimental Abstained / OOD Signal):** `source="ShadowE1"`, `is_experimental_model=True`, `abstention_status=True`, `domain_compatibility="OOD_DOMAIN_SHIFT"`, `preferred_action="BLOCK_IP"` -> Blocked (`guardian_approved=False`, `status="BLOCKED_BY_GUARDIAN"`).
- **Unit & API Gate (`tests/test_phase6_7_1_cyberheal_validation.py`):** Confirmed `experimental_model_gate` triggers cleanly for both `ood_detected=True` and `abstention_status=True` while allowing corroborated `MONITOR_TELEMETRY` observation if explicitly requested without disruptive scope.
