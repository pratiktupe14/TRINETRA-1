# TRINETRA v1.0 — Technical Architecture

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System (`SIH26153`)  
**Release:** v1.0 (`Phase 6.9.3`) | **Governance:** `SAFE_MODE=True` (Offline Research & Local Lab Only)  
**Primary Workspace:** `D:\TRINETRA\TRINETRA-main`

---

## 1. Architectural Overview & Strict Decoupling Boundaries

TRINETRA separates **telemetry schema boundaries**, **active production dynamics vs. unpromoted shadow research**, and **governed autonomous decision-making** across four orthogonal layers:

```text
Authorized Traffic / Replay Source
  ├── Domain A (CIC-IDS2017, CSE-CIC-IDS2018, Live Wi-Fi / PCAP 78-D -> 280-D State)
  │     ├── Production Forecaster: StateResidualDynamicsModel (143,816 params, FROZEN)
  │     └── Shadow Research Engine: ShadowIntelligenceService (C, D1-D3, E1-E2, F, G1-G3 — UNPROMOTED)
  └── Domain B (CTU-13 Argus BiNetFlow 14-D -> 31-D / 65-D Bin Vectors — STRICTLY SEPARATE)
        └── NetFlow Surrogate + G2_ctu13 / G3_ctu13 / D4 (never padded into 280-D)
  │
  ▼
Evidence & Correlation Bus (PredictiveTriggerGate + 6-Signal MultiSignalCorrelationEngine)
  │
  ▼
CyberHeal Deterministic Multi-Agent Pipeline (CommanderAgent + 11 LangGraph Nodes + LabAdapter)
  ├── Non-Bypassable GuardianSafetyEngine (Policy v4.2.0: 18+ checks, SHA-256 proposal hash, OOD/experimental block)
  └── Cryptographic Human Approval Gate -> SafeSimulationEnvironment / Disposable 127.0.0.1 Lab
  │
  ▼
WAL SQLite v2 Store (`cyberheal.db` — 12 tables, SHA-256 hash-chained `audit_events`) + React 18 SOC Console (18 modules)
```

Visual Diagram: [03_trinetra_v1_architecture.svg](file:///D:/TRINETRA/TRINETRA-main/artifacts/phase6_9_3_charts/03_trinetra_v1_architecture.svg)

---

## 2. Feature & Telemetry Schemas

### 2.1 Domain A — Canonical `280-D` Network State (`src/shield_rca/network_state/state_schema.py`)
Aggregated over causal sliding windows of `20` flows (stride `10` for flow-indexed data) or `30s` uniform time bins (CSE-CIC-IDS2018 / live monitoring), strictly **zero IP/MAC/hostname identifiers**:
- **Continuous Summary (`30 × 5 = 150-D`)**: mean, std, median, p90, p99 across 30 core bidirectional traffic metrics (duration, packet/byte rates, IAT statistics, subflow & window bytes).
- **TCP Flag Distributions (`12 × 4 = 48-D`)**: FIN, SYN, RST, PSH, ACK, URG, CWR, ECE & directional flags.
- **Traffic Shape & Ratios (`33 × 2 = 66-D`)**: packet/byte asymmetry, directional header ratios, IAT skewness summaries.
- **Endpoint Diversity (`6-D`)**: normalized port/protocol entropy & distinct destination port dispersion.
- **Macro Behavioral Indicators (`10-D`)**: active/idle transition ratios, flow density, burst intensity.

### 2.2 Domain B — Native Argus NetFlow (`14-D -> 31-D` Surrogate & `65-D` Research Space)
Implemented in `src/shield_rca/netflow_surrogate/` with `world_model_280d_compatible = False`:
- Respects unidirectional Argus `.binetflow` schema differences vs. bidirectional CICFlowMeter features.
- Prevents zero-padding distortion against the `280-D` World Model; dispatches correlated Botnet/C2 incidents to CyberHeal with explicit Domain B provenance.

---

## 3. Backend Service, Security & Persistence Architecture

### 3.1 FastAPI Application (`configs/api/main.py`)
Mounted across 9 routers (`api_router`, `predict_router`, `monitor_router`, `cyberheal_v42_router`, `incident_router`, `correlation_router`, `dashboard_router`, `research_router`, `shadow_router`):
- **Total FastAPI Endpoints (Observed Route Introspection):** **126** HTTP method-path pairs (`125` unique HTTP paths) + **1** WebSocket (`/api/v1/monitor/ws`, single-use 30s CSPRNG `ws_ticket` auth via `POST /api/v1/auth/operator-verify`).
- **Mandatory Operator Auth (`configs/api/security.py`):** **24** sensitive operational mutations (`X-TRINETRA-Token` or `Authorization: Bearer`) return HTTP `401` when unauthenticated; RBAC roles cover `operator`, `auditor`, `analyst`.
- **Report Download Sandboxing (`configs/api/dashboard_routes.py`):** Phase 6.9.2 hardened `GET /api/v1/dashboard/reports/download` to reject `artifacts/runtime_logs/`, dotfiles/secrets (`.trinetra_operator_token`), binary checkpoints (`.pt`, `.joblib`), `.db` files, and `../` traversal, allowing only `.json`, `.csv`, `.md`, `.txt`, `.pdf`, `.yaml`, `.yml`.

### 3.2 Persistent WAL SQLite Schema v2 (`src/shield_rca/cyberheal_db.py`)
`artifacts/incidents/cyberheal.db` (`257` operational incidents preserved bit-identical; `PRAGMA integrity_check = ok`) comprises **11 application tables + `schema_migrations` (12 SQLite tables total)**:
1. `schema_migrations` (Schema version tracking `v1`, `v2`)
2. `incidents` (Primary incident lifecycle, state machine, evidence/plan summaries)
3. `incident_evidence` (`DIRECT_OBSERVATION`, `MODEL_INDICATOR`, `HEURISTIC`, `HISTORICAL_RESEARCH` + polarity)
4. `agent_executions` (Per-agent `input_ref_json`, `output_ref_json`, latency, retries)
5. `response_proposals` (5 allowlisted actions, blast radius, canonical SHA-256 `proposal_hash`)
6. `guardian_decisions` (All deterministic Guardian check outputs & precedence verdict)
7. `human_approvals` (CAS atomic PENDING / APPROVED / REJECTED / REVOKED / EXPIRED store)
8. `response_executions` (`idempotency_key` unique fence, before/after state snapshots)
9. `verification_records` (Before-vs-after Threat Reduction Ratio `TRR`, `historical_traffic_separated`)
10. `audit_events` (`seq`, `prev_event_hash`, `event_hash` tamper-evident SHA-256 chain)
11. `reflective_learning_records` (Offline human-curated RLM records; zero auto-retrain)
12. `replay_sessions` (PCAP/CSV/NetFlow replay metadata & linked incident IDs)

---

## 4. Safety Invariants & Execution Fencing

- **Non-Bypassable `SAFE_MODE=True` (`GuardianSafetyEngine.evaluate_proposal`):** Enforced across API startup, `CommanderAgent`, `GuardianSafetyEngine`, `ExecutorAgent`, `LabExecutionAdapter`, and React UI.
- **Zero OS Firewall / Kernel Changes (`execution_fence.py`):** `ExecutionFence` issues single-use monotonic fencing tokens bound to incident state and cancels timed-out `ThreadPoolExecutor` workers so late results cannot mutate completed incidents.
- **Isolated `127.0.0.1` Loopback Laboratory (`lab_environment.py`, `lab_executor.py`):** Supports measurable HTTP `403` connection restriction, service isolation (`HTTP 503`), and automatic rollback (`HTTP 200`) strictly against registered disposable loopback proxies (`lab_env_id` validated against `"PRODUCTION"`, `"HOST"`, `"SYSTEM"`).
