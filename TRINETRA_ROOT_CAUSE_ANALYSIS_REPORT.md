# TRINETRA Phase 6.7.1 — Root Cause Analysis & Multi-Agent Diagnostic Report

**Date:** 2026-12-18  
**Component Scope:** `DiagnosisAgent`, `IntakeAgent`, `SentinelAgent`, `ThreatIntelAgent`, `CausorAgent`, `CommanderAgent`

---

## 1. Multi-Agent Investigation Pipeline

CyberHeal executes a strictly ordered, SQLite-tracked investigation sequence prior to remediation planning:

1. **`DiagnosisAgent` (`src/shield_rca/agent_orchestrator.py`)** coordinates **`IntakeAgent`** (alert normalization, provenance stamping, deduplication context) and **`SentinelAgent`** (structured telemetry & anomaly parsing, numeric threshold checks).
2. **`ThreatIntelAgent` (`src/shield_rca/langgraph_core.py`)** queries 100% offline local IOC and `AssetContext` stores for host criticality (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`, `UNKNOWN`), service bindings, and historical indicators.
3. **`CausorAgent` (`src/shield_rca/langgraph_core.py`)** synthesizes normalized anomalies, asset metadata, threat intelligence, and forecast/residual feature drivers into a structured `RootCauseAnalysis` dossier.

---

## 2. Structured Root Cause Evidence Output

Each `CausorAgent` execution produces an explicit, auditable breakdown containing:
- **Primary Hypothesis:** e.g., volumetric flood / brute-force / infiltration / botnet C2 / exfiltration with confidence estimation.
- **Supporting Evidence:** Specific observed metric anomalies, attack stage hints, and matched local IOCs.
- **Conflicting & Missing Evidence:** Explicitly surfaces absent corroboration (e.g., missing telemetry or unverified asset criticality) rather than fabricating certainty.
- **Alternative Hypotheses:** Ranked non-malicious or adjacent explanations (e.g., authorized load test, misconfigured scanner) preserved for SOC operator review.

---

## 3. Observed Validation Performance

Across the 14 controlled Phase 6.7.1 scenarios (`TRINETRA_CYBERHEAL_WORKFLOW_VALIDATION.json`):
- **Total Persisted Agent Executions:** `115` rows in `agent_executions`.
- **Mean Individual Agent Step Duration:** `28.126 ms`.
- **Timeout Guard Validation (Scenario #13 — `INC-671-S13`):** Injecting a simulated blocking stall into `CausorAgent` under `agent_timeout_s=0.05` caused `CommanderAgent._run_agent_tracked` (`ThreadPoolExecutor` deadline enforcement) to abort waiting cleanly, log `status="TIMEOUT"` to `agent_executions`, escalate `INC-671-S13` fail-closed to `IncidentStatus.ESCALATED`, reset `state.agent_timeout_s = None` so `ScribeAgent` completed hash-chained closure (`INCIDENT_CLOSED_NON_RESOLVED`) without hitting `PlannerAgent` or `ExecutorAgent`.

![Agent Step Latency Breakdown](file:///D:/TRINETRA/TRINETRA-main/artifacts/phase6_7_1_charts/02_agent_step_latency_breakdown.png)
