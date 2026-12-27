# TRINETRA v1.0 — CyberHeal AI Agents & Orchestration Documentation

**Engine:** Deterministic Multi-Agent Pipeline (`src/shield_rca/agent_orchestrator.py` + `src/shield_rca/langgraph_core.py`)  
**Scope:** Strictly `SAFE_MODE=True` (Virtual Simulation + Registered `127.0.0.1` Loopback Lab Only)

---

## 1. Orchestration Architecture (`11 LangGraph BaseAgent Nodes + 4 Orchestration Helpers`)

All agent executions emit structured `input_ref_json`, `output_ref_json`, latency, retry count, and `downstream_destination` telemetry into SQLite `agent_executions`, protected by `ExecutionFence` (`src/shield_rca/execution_fence.py`) against slow-thread commits, stale plans, and post-revocation resumption.

| # | Component / Agent Role | Implementation Class & Module | Primary Responsibilities | Downstream Handoff |
|---|---|---|---|---|
| 1 | **Commander Orchestrator** | `CommanderAgent` (`agent_orchestrator.py`) | Incident intake, deduplication, agent timeout management, approval pause/resume CAS | `DiagnosisAgent` / `ApprovalGate` |
| 2 | **Intake Normalization Node** | `IntakeAgent` (`langgraph_core.py`) | Normalizes alert payload, assigns trace/provenance, deduplicates 300s windows | `SentinelAgent` |
| 3 | **Diagnosis Wrapper** | `DiagnosisAgent` (`langgraph_core.py`) | Coordinates `IntakeAgent` -> `SentinelAgent` intake-to-anomaly synthesis | `ThreatIntelAgent` |
| 4 | **Telemetry Sentinel Node** | `SentinelAgent` (`langgraph_core.py`) | Extracts statistical anomalies, drift/risk spikes, and evidence class tags | `ThreatIntelAgent` |
| 5 | **Threat Intelligence Node** | `ThreatIntelAgent` (`langgraph_core.py`) | 100% offline local IOC (`ioc_store.py`) & `AssetContextStore` lookup (zero external HTTP) | `CausorAgent` |
| 6 | **Root Cause Analysis Node** | `CausorAgent` (`langgraph_core.py`) | Synthesizes multi-hypothesis RCA & MITRE ATT&CK stage (`stage_mapper.py`) | `PlannerAgent` |
| 7 | **Response Planner Node** | `PlannerAgent` (`langgraph_core.py`) | Selects least-disruptive action among 5 allowlisted responses + rollback plan + SHA-256 `plan_hash` | `GuardianAgent` |
| 8 | **Safety & Blast-Radius Gate** | `GuardianAgent` / `GuardianSafetyEngine` (`guardian_engine.py`) | **Non-bypassable 18+ check gate** (`safe_mode`, protected assets, OOD/experimental block, injection/CIDR guard) | `ApprovalGate` or `ExecutorAgent` or `Escalator` |
| 9 | **Human Governance Gate** | `ApprovalGate` + `IncidentApprovalStore` (`incident_approval_store.py`) | Atomic SQLite CAS PENDING/APPROVED/REJECTED/REVOKED/EXPIRED (`HTTP 410` on expired/revoked) | `ExecutorAgent` |
| 10 | **Bounded Response Executor** | `ExecutorAgent` (`langgraph_core.py`) & `LabExecutionAdapter` (`lab_executor.py`) | Executes solely against `SafeSimulationEnvironment` or allowlisted `DisposableCyberLab` (`127.0.0.1`) | `VerifierAgent` |
| 11 | **Independent Verifier Node** | `VerifierAgent` (`langgraph_core.py`) & `PostRemediationVerifier` | Computes Threat Reduction Ratio (`TRR`), verifies external HTTP/TCP lab probes, triggers rollback if failed | `FinalStatusAgent` |
| 12 | **Operator Escalation Node** | `EscalationAgent` (`langgraph_core.py`) | Halts unsafe/timed-out/failed workflows fail-closed into `ESCALATED` for human SOC triage | `SQLiteAuditChain` |
| 13 | **Incident Closure Broker** | `FinalStatusAgent` (`agent_orchestrator.py`) | Reconciles verified vs rolled-back vs escalated outcome into canonical terminal state | `ReflectiveLearningAgent` |
| 14 | **Offline Experience Capture** | `ReflectiveLearningAgent` (`langgraph_core.py`, `experience_intelligence.py`) | Captures sanitized post-incident experience tags; excludes `INC-DBG` & enforces `HISTORICAL_DATASET` separation | `ScribeAgent` |
| 15 | **Tamper-Evident Scribe** | `ScribeAgent` (`langgraph_core.py`, `blockchain.py`) | Compiles dossier & appends SHA-256 `prev_event_hash -> event_hash` audit record | `cyberheal.db` |

---

## 2. Authoritative Guardian Precedence (`Policy v4.2.0`)

`GuardianSafetyEngine.evaluate_proposal` evaluates **19 named deterministic checks** (expanding the original 18 checks with `lab_isolation_gate` and security guards):
- `safe_mode`, `supported_action`, `valid_target`, `lab_isolation_gate`, `asset_identity`, `protected_asset_check`, `evidence_sufficiency`, `evidence_freshness`, `conflicting_evidence`, `proposal_integrity`, `proposal_expiry`, `blast_radius`, `duplicate_execution`, `incident_status`, `simulation_environment`, `known_safety_context`, `experimental_model_gate`, `broad_action_scope`, `command_injection_guard`.

Outcomes strictly enforce precedence:
1. `BLOCKED` / `INVALID_PROPOSAL` on `SAFE_MODE != True`, shell metacharacters, `/0`–`/23` CIDRs, duplicate execution, or unallowlisted lab target.
2. `INTEGRITY_FAILURE` / `EXPIRED_PROPOSAL` on SHA-256 `plan_hash` mismatch or TTL expiration.
3. `INSUFFICIENT_EVIDENCE` whenever `is_experimental_model=True`, `ood_detected=True`, `abstention_status=True`, or confidence `< 0.70` for non-monitoring actions.
4. `PROTECTED_ASSET` / `UNKNOWN_SAFETY` when target criticality is `CRITICAL`, in maintenance, or `UNKNOWN` for disruptive actions (`BLOCK_IP`, `QUARANTINE_SERVICE`, `RESTART_SERVICE`).
5. `REQUIRE_HUMAN_APPROVAL` for high-impact or protected-context proposals, or `ALLOW_SIMULATION` solely for verified simulation-safe remediation.
