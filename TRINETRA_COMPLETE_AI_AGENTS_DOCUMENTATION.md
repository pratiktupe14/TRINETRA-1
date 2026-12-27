# TRINETRA — Complete AI Agents & CyberHeal Orchestration Documentation

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System  
**Reconciled Component Count:** **`15` Implemented Agent & Orchestration Classes** (`11` LangGraph `BaseAgent` workflow nodes in [langgraph_core.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/langgraph_core.py) + `4` orchestrator/helper classes in [agent_orchestrator.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/agent_orchestrator.py)) mapped to **`12` UI cards** on the AI Agent Command Centre.  

---

## 1. Epistemic Distinction: Autonomous AI vs. Deterministic Workflow & Rule Helpers

A core scientific principle of TRINETRA is **never misrepresenting rule-based workflow code as generative LLMs**:

| Class / Component Group | Real Mechanism in Code | Predictive AI vs. Deterministic Logic |
| :--- | :--- | :--- |
| **World Model Inference (`StateResidualDynamicsModel`, `TemporalContextResidualModel`)** | PyTorch neural dynamics + empirical feature scaling (`StandardScaler`) predicting continuous $\hat{S}_{t+k}$ trajectories | **Statistical / Neural ML Component** (PyTorch forward pass) |
| **Causal Logistic & Tree Pre-Onset Baselines** | scikit-learn `LogisticRegression` & `HistGradientBoostingClassifier` evaluated in Phase 4.3 research benchmark | **Statistical ML Research Baselines** |
| **Multi-Signal Threat Correlator (`MultiSignalCorrelationEngine`)** | Weighted correlation across 6 deterministic/statistical signals (`WORLD_MODEL`, `SENTINEL`, `STATISTICAL_ANOMALY`, `NETWORK_BEHAVIOUR`, `THREAT_INTEL`, `ASSET_CONTEXT`) | **Heuristic / Hybrid Scoring** |
| **`11` LangGraph `BaseAgent` Nodes + `4` Orchestrator Classes** | Deterministic Python state transformers (`AgentState -> AgentState`) operating over structured Pydantic telemetry, SQLite stores, policy thresholds, blast-radius lookups, and simulation control | **Deterministic Rule- & Policy-Driven Workflow Agents** *(No external LLM API calls or prompt generation inside CyberHeal)* |
| **Reflective Learning Mechanism (`RLMReflectionEngine`, `ReflectiveLearningAgent`)** | Deterministic comparison of pre- vs. post-incident `risk_score`, `verification_passed`, and Guardian veto outcomes (`LearningRecommendation`); **`RLM_AUTONOMOUS_MUTATION_FORBIDDEN = True`** | **Deterministic Metric-Driven Governance Engine** *(NOT an LLM and NEVER self-retrains checkpoints)* |

*(Note: [agents.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/agents.py) contains legacy Phase 0/Supabase compatibility prototypes `SentinelAgent`, `CausorAgent`, `PlannerAgent`, `GuardianAgent`, `ScribeAgent` preserved only for backwards import compatibility with [routes.py](file:///D:/TRINETRA/TRINETRA-main/configs/api/routes.py); all operational CyberHeal orchestration executes through `CommanderAgent` and `ShieldLangGraph`.)*

---

## 2. Orchestration Topology & Workflow Routing

```mermaid
flowchart TD
  Trigger["Trigger Event / /incidents/correlate"] --> Cmd["CommanderAgent (agent_orchestrator.py)"]
  Cmd --> Diag["DiagnosisAgent (Intake + Sentinel Synthesis)"]
  Diag --> Graph["ShieldLangGraph.execute_workflow(state)"]

  subgraph Phase1_3["Stages 1-5: Investigation & Planning"]
    Intake["1. IntakeAgent"] --> Sent["2. SentinelAgent"]
    Sent --> TI["3. ThreatIntelAgent (Offline IOC & AssetContext)"]
    TI --> Caus["4. CausorAgent (Evidence-Separated RCA)"]
    Caus --> Plan["5. PlannerAgent (Least-Disruptive 5-Action Plan)"]
  end

  subgraph SafetyGate["Stages 6-7: Safety & Human Gate"]
    Guard["6. GuardianAgent -> GuardianSafetyEngine (18 Checks)"]
    Gate["ApprovalGate / Human plan_hash CAS Gate"]
  end

  subgraph Execution["Stages 8-12: Isolated Action, TRR & Closure"]
    Exec["7. ExecutorAgent (SafeSimulationEnvironment)"]
    Ver["8. VerifierAgent (PostRemediationVerifier TRR)"]
    RLM["10. ReflectiveLearningAgent (Offline RLM JSONL/SQLite)"]
    Esc["9. EscalationAgent"]
    Scribe["11. ScribeAgent (Audit Hash Chain)"]
    Fin["FinalStatusAgent (Honest Terminal Verdict)"]
  end

  Plan --> Guard
  Guard -- "Vetoed" --> RLM
  Guard -- "Allowed / Human Needed" --> Gate
  Gate -- "PENDING_APPROVAL Pause" --> Wait["Operator Approve + Execute (HTTP 409 tamper / 410 expiry)"]
  Wait -- "resume_after_approval()" --> Exec
  Gate -- "AUTO_TRIGGER & SAFE" --> Exec
  Exec --> Ver
  Ver -- "Failed & retry<=max" --> RLM --> Sent
  Ver -- "Failed & exhausted" --> Esc --> Scribe
  Ver -- "Verified Passed" --> RLM --> Fin --> Scribe
```

---

## 3. Complete Specification of All `15` Implemented Classes + Domain Engines

### A. Orchestrator & Control Classes (`src/shield_rca/agent_orchestrator.py` — `4` Classes)

1. **`CommanderAgent`** (OrchestratorCoordinator, Stage `0 / Resume`)
   - **Responsibilities:** Central lifecycle coordinator launching `initiate_response(state)` and resuming human-approved execution via `resume_after_approval(approval_id, operator_id)`, emitting WebSocket events and persisting normalized dossier artifacts.
   - **Input / Output Data:** Accepts Pydantic `AgentState` or `(approval_id, operator_id)`; returns updated `AgentState` (`status="PENDING_APPROVAL"`, `"BLOCKED_BY_GUARDIAN"`, `"RESOLVED"`, `"SIMULATION_FAILED"`, etc.).
   - **Activation Conditions:** Triggered by `POST /api/v1/incidents/correlate`, `PredictiveIncidentAdapter`, or `POST /api/v1/approvals/{id}/execute`.
   - **Communication:** Invokes `DiagnosisAgent`, `ShieldLangGraph` (`ThreatIntelAgent`, `CausorAgent`, `PlannerAgent`, `GuardianAgent`, `ExecutorAgent`, `VerifierAgent`, `ReflectiveLearningAgent`, `ScribeAgent`), `ApprovalGate`, `FinalStatusAgent`, and `IncidentApprovalStore`.
   - **Safety Restrictions:** Cannot bypass `GuardianSafetyEngine`; enforces `SAFE_MODE=True`, checks `verify_approval_plan_integrity()`, and executes only pre-approved plans after `PENDING_APPROVAL` pause.
   - **Validation Result:** `TRINETRA_AGENT_WORKFLOW_VALIDATION.json` verified synthetic (`INC-CMD-OK-5B2C16 -> RESOLVED`) and real CIC-IDS2017 DDoS (`SCEN-11 -> INC -> RESOLVED`, 10 traced execution steps); Phase 5.3 Demo C confirmed `INC-9C94712D -> RESOLVED`.

2. **`DiagnosisAgent(BaseAgent)`** (OrchestratorHelper, Stages `1-2`)
   - **Responsibilities:** Synthesizes `IntakeAgent` target validation/IP normalization and `SentinelAgent` telemetry anomaly extraction during orchestrated initialization, registering structured initial evidence in `incident_evidence`.
   - **Input / Output Data:** Raw `alert_payload`, `anomalies`, `target_ip`, `predictive_reasons` -> normalized target context + initial `SUPPORTING` evidence entries.
   - **Activation / Safety:** First step executed by `CommanderAgent.initiate_response`; read-only over target assets, never triggers containment.

3. **`ApprovalGate`** (AuthorizationHelper, Stage `7`)
   - **Responsibilities:** Evaluates policy gates determining whether an incident must pause for explicit human SOC authorization (`PENDING_APPROVAL`) vs proceeding when `AUTO_TRIGGER` criteria (`SAFE` action, `<= MEDIUM` asset, non-restricted stage, Guardian approved) are satisfied.
   - **Input / Output Data:** `(AgentState, guardian_result)` -> `requires_human_approval` flag, `HumanApprovalRecord` with SHA-256 `proposal_hash` and UTC `expires_ts`.
   - **Decision Logic & Safety:** Any Guardian `REQUIRE_HUMAN_APPROVAL`, `ActionSafety.GUARDED`, `UNKNOWN` safety/criticality, or `HIGH`/`CRITICAL` asset strictly forces `PENDING_APPROVAL`. Verified blocking unapproved execution in Demo C/D (`401`/`409`/`410`).

4. **`FinalStatusAgent(BaseAgent)`** (TerminalStateHelper, Stage `10`)
   - **Responsibilities:** Computes honest terminal incident classification without masking failures as successes.
   - **Input / Output Data:** Reads `guardian_approved`, `approval_status`, `verification_passed`, `simulation_status`, `rollback_status`, `escalated` -> emits exact terminal status (`RESOLVED`, `BLOCKED_BY_GUARDIAN`, `REJECTED`, `APPROVAL_EXPIRED`, `SIMULATION_FAILED`, `ROLLED_BACK_SIMULATED`, `ESCALATED`).
   - **Validation Result:** Verified across all Phase 5.2/5.3 failure, rejection, block, rollback, and success paths (`SCEN-11`, Demos C–E).

---

### B. LangGraph `BaseAgent` Nodes (`src/shield_rca/langgraph_core.py` — `11` Nodes)

*(All `11` nodes inherit `BaseAgent`, validate finite values, write execution records into SQLite `agent_executions`, emit optional WS updates via `MonitoringEventType`, and hold `Can_Bypass_Guardian = False` except `GuardianAgent` which is authoritative.)*

| # | Node Class | Stage | Responsibilities & Decision Logic | Inputs -> Outputs | Activation & Safety Restrictions | Verified Validation |
| :-: | :--- | :---: | :--- | :--- | :--- | :--- |
| 1 | `IntakeAgent` | 1 | Validates/sanitizes `incident_id`, IP/host, severity, and registers initial alert provenance | Raw `alert_payload` -> `normalized_ip`, intake log & evidence | Entry step of `ShieldLangGraph`; rejects malformed wildcards | Verified in direct LangGraph & API pipelines |
| 2 | `SentinelAgent` | 2 | Extracts & normalizes traffic anomalies (`flow_packets_per_s`, risk spikes, drift) | Telemetry stream / `anomalies` -> structured anomaly evidence | Runs post-Intake or on bounded retry loop; read-only | Demo C (`45632` pkts/s anomaly logged); `SCEN-01..11` |
| 3 | `ThreatIntelAgent` | 3 | Queries offline `ThreatIntelStore` & `AssetContextStore` (`threat_intel/engine.py`) | `target_ip` -> IOC matches, asset role/criticality, maintenance state | Read-only offline JSON/memory lookup; **zero external API calls** | Verified (`0` external calls); Demo C/D |
| 4 | `CausorAgent` | 4 | Constructs evidence-separated RCA hypotheses separated into `SUPPORTING`, `CONFLICTING`, `MISSING` items + explicit uncertainty | Telemetry anomalies + ThreatIntel + WM attribution -> `root_causes` + evidence polarity | Never fabricates MITRE IDs; marks sparse telemetry uncertainty | Demo C & P5.2 dossier evidence polarity verified |
| 5 | `PlannerAgent` | 5 | Generates least-disruptive `ResponseProposal` across the **5-action taxonomy** (`MONITOR_TELEMETRY`, `RATE_LIMIT_IP`, `BLOCK_IP`, `QUARANTINE_SERVICE`, `RESTART_SERVICE`), rollback steps, and rejected alternatives | `root_causes`, stage, asset criticality -> typed `remediation_plan`, `rollback_plan`, SHA-256 `plan_hash` | Sorted least-disruptive first; never emits shell/firewall commands | Demo C (`RATE_LIMIT_IP` hashed); `SCEN-11` (`MONITOR_TELEMETRY`) |
| 6 | `GuardianAgent` | 6 | Invokes `GuardianSafetyEngine v4.2.0` (`18` checks `G-01..G-18`) and blast-radius assessment | `ResponseProposal`, `AssetContext`, freshness, `plan_hash`, `SAFE_MODE` -> `guardian_approved`, decision type, blast radius | **Authoritative non-bypassable gate**; vetoes `CRITICAL` quarantine (`PROTECTED_ASSET`), `UNKNOWN` safety, expired/tampered plans | Demo D (`BLOCKED_BY_GUARDIAN`, `0` sims); `174` DB rows |
| 7 | `ExecutorAgent` | 8 | Dispatches authorized plan solely to `SafeSimulationEnvironment` | Approved `AgentState` (`APPROVED`/`AUTO_APPROVED` + valid `plan_hash`) -> `execution_results` (`state_before`, `state_after`, `rollback_state`) | Re-checks Guardian & `SAFE_MODE=True`; `real_os_mutated=False`; unique `idempotency_key` | Demo C (`COMPLETED_SIMULATED`, `real_os_mutated=false`) |
| 8 | `VerifierAgent` | 9 | Invokes `PostRemediationVerifier` to compute $TRR = \frac{R_{\text{before}} - R_{\text{after}}}{R_{\text{before}} + \epsilon}$ and check `risk_after <= max_residual_risk` | `before_metrics`, `after_metrics`, simulation state -> `VerificationReport`, `verification_passed` | Distinguishes `VERIFIED_SIMULATED` from historical replay; triggers bounded retry / RLM on failure | Demo C (`VERIFIED_SIMULATED`); P5.2 failure -> `SIMULATION_FAILED` |
| 9 | `EscalationAgent` | 10 | Escalates Guardian-blocked, verification-failed, retry-exhausted, or rollback-failed incidents to SOC Tier-2/3 | Failed `AgentState`, failure reason -> `escalated=True`, `ESCALATED` / `ESCALATED_FINAL` | Bounded retry guard (`max_retries=1` default prevents infinite loops) | P5.2 `INC-LG-ESC-6A7E37 -> ESCALATED_FINAL`; Demo D rollback fail -> `ESCALATED` |
| 10 | `ReflectiveLearningAgent` | 11 | Calls `RLMReflectionEngine` (`Capture -> Compare -> Reflect -> Recommend -> Store`) | Full incident outcome, TRR, Guardian outcome -> `LearningRecord` (`REVIEW_POLICY`, `NO_CHANGE`, etc.) | **`RLM_AUTONOMOUS_MUTATION_FORBIDDEN = True`**; offline JSONL + SQLite only; human review status `PENDING_REVIEW` | Demo C (`1` RLM record, `autonomous_model_mutation=false`); P5.2 `review -> ACCEPTED_FOR_RESEARCH` |
| 11 | `ScribeAgent` | 12 | Finalizes incident logs, appends `audit_events` SHA-256 chain entry, updates `blockchain.json`, saves crash checkpoint | Complete `AgentState` -> final DB persistence & hash-linked closure | Append-only audit chain; preserves pre-existing chain integrity | Demo C (`4` audit events, `overall_valid=true`); `801` live DB audit events |

---

### C. Supporting Domain Engines Powering Agent Decisions
- **`GuardianSafetyEngine` (`src/shield_rca/cyberheal/guardian_engine.py`, `v4.2.0`):** Implements checks `G-01`..`G-18` (including `safe_mode`, `supported_action`, `valid_target`, `asset_identity`, `protected_asset_check`, `evidence_sufficiency` (`confidence >= 0.70`), `evidence_freshness` (`<= 3600s`), `proposal_integrity`, `proposal_expiry`, `blast_radius`, `duplicate_execution`, `maintenance_window_check`).
- **`SafeSimulationEnvironment` (`cyberheal/simulation_env.py`) & `SafeRemediationExecutor` (`safe_remediation.py`):** In-memory virtual dictionaries (`_monitored_hosts`, `_rate_limited_ips`, `_blocked_ips`, `_quarantined_services`, `_restarted_services`) with deterministic rollback and explicit dual-flag live-OS block.
- **`PostRemediationVerifier` (`post_verification.py`):** Computes TRR with strict `math.isfinite` input validation; `meets_reduction` & `meets_residual` gates prevent false closure.
- **`SentinelSignalAdapter` (`threat_intel/signals.py`):** Normalizes monitoring/flow anomalies into `SIGNAL_B_SENTINEL` and `SIGNAL_D_NETWORK_BEHAVIOUR` for `MultiSignalCorrelationEngine`.
