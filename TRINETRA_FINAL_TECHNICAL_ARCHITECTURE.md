# TRINETRA — Final Technical Architecture Specification

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System  
**Architecture Baseline:** Phase 5.3 Verified (`127.0.0.1` Offline Single-Host Stack)  

---

## 1. Three Decoupled Plane Architecture

TRINETRA strictly separates three distinct planes so experimental model evaluation, heterogeneous flow schemas, and operational CyberHeal incident handling can never silently corrupt one another:

1. **Plane A — Active & Shadow World Model Plane (`src/shield_rca/world_model/`, `network_state/`):**
   - **Active Inference Contract:** `PredictiveService` feeds raw `float32` `280-D` vectors (`state_schema.py v1.0.0`, `5` groups: `150 + 48 + 66 + 6 + 10`) into `artifacts/world_model/best_model.pt` (`StateResidualDynamicsModel`, `143,816` params).
   - **Isolated Shadow Plane:** `ShadowWorldModelWrapper` / `OptimizedShadowWorldModelWrapper` (`shadow_wrapper.py`) execute `Candidate C` (`TemporalContextResidualModel`, `195,912` params, `77ecac27...`) on deep-copied snapshots standardized via `state_scaler.joblib` (`91c97144...`), keeping Shadow metrics read-only and excluded from triggering mitigation.
2. **Plane B — Isolated Native Argus NetFlow Boundary (`src/shield_rca/netflow_surrogate/`):**
   - Processes CTU-13 `.binetflow` tables (`14` recommended Argus fields) into `31-D` causal flow/host vectors (`feature_extractor.py`) and `65-D` 30-second temporal windows (`dataset_loader.py` / forecasting research).
   - Enforces **`world_model_280d_compatible = False`** across `/api/v1/netflow/status` and `/api/v1/netflow/analyze` so Native NetFlow data never feeds incompatible 280-D checkpoints.
3. **Plane C — CyberHeal Operational Control & Audit Plane (`src/shield_rca/cyberheal_db.py`, `agent_orchestrator.py`, `langgraph_core.py`, `cyberheal/`):**
   - Governs correlation, root-cause synthesis, deterministic 5-action planning (`MONITOR_TELEMETRY`, `RATE_LIMIT_IP`, `BLOCK_IP`, `QUARANTINE_SERVICE`, `RESTART_SERVICE`), non-bypassable 18-check `GuardianSafetyEngine`, cryptographic human `plan_hash` approvals, in-memory `SafeSimulationEnvironment`, TRR post-verification, and SHA-256 hash-chained persistence (`SAFE_MODE=True`).

```mermaid
flowchart TB
  subgraph Client["Browser Client (127.0.0.1:5173 / 4173)"]
    React["React 18 + Vite 6.4.3 (1,618 Modules, Light Theme)"]
    AuthCtx["OperatorAuthContext (X-TRINETRA-Token + 30s ws_ticket)"]
  end

  subgraph Edge["FastAPI Security Boundary (127.0.0.1:8000)"]
    CORS["CORS Loopback Allowlist"]
    MW["SecurityBoundaryMiddleware (Headers, CSP, Origin Check, 401 Gate)"]
    Routers["8 FastAPI Routers (95 HTTP Pairs / 94 Paths + 1 WS)"]
  end

  subgraph Core["Domain Engines"]
    Stream["StreamingFlowMonitor + PacketParser + ReplayEngine"]
    WM["PredictiveService + TriggerGate + Research API"]
    Orch["CommanderAgent + ShieldLangGraph (15 Classes)"]
    Guard["GuardianSafetyEngine (18 Checks) + SafeSimulationEnv"]
  end

  subgraph Storage["Persistent & Read-Only Artifacts"]
    DB["SQLite WAL v2 (cyberheal.db: 11 Domain Tables + schema_migrations)"]
    Chain["audit_events Hash Chain + blockchain.json + RLM JSONL"]
    Ckpts["4 Protected Checkpoints/Scalers (SHA-256 Verified)"]
  end

  React --> AuthCtx --> MW --> Routers
  Routers --> Stream --> WM --> Orch --> Guard
  Orch --> DB
  Guard --> DB
  DB --> Chain
  WM -. reads .-> Ckpts
```

---

## 2. Backend Module & FastAPI API Architecture (`95` HTTP Pairs + `1` WebSocket)

Entry points: [run_backend.py](file:///D:/TRINETRA/TRINETRA-main/run_backend.py) binds `TRINETRA_HOST` (default `127.0.0.1`) and `TRINETRA_PORT` (`8000`) to `api.main:app` ([configs/api/main.py](file:///D:/TRINETRA/TRINETRA-main/configs/api/main.py)). Notice `cyberheal_v42_router` is mounted before `incident_router` so static `/api/v1/incidents/filter` takes precedence over dynamic `/api/v1/incidents/{incident_id}`.

| Router Module | Prefix / Path Scope | Responsibility Summary | Auth Classification |
| :--- | :--- | :--- | :--- |
| `configs/api/security.py` | `/`, `/health`, `/api/v1/auth/operator-verify` | Root health probe (exposes `sensitive_auth_enforced`, `global_mutation_token_env_set`), operator verification + single-use 30s `ws_ticket` issuance | `GET` public local; `/operator-verify` Mandatory Token |
| `configs/api/routes.py` | `/run`, `/incidents*`, `/logs/*`, `/simulate/*`, `/trace/*`, `/webhook/*` | Legacy pipeline/simulation triggers, trace replay & webhook ingestion (`11` routes) | Mandatory Operator Token on mutations (`POST`) |
| `configs/api/predict_routes.py` | `/api/v1/predict/*` | Multi-horizon forecast, PCAP/CSV/state/flow inference, risk, stage, explain, trigger gate (`10` routes) | `model-info` read; mutations use Optional Global Token |
| `configs/api/monitor_routes.py` | `/api/v1/monitor/*` + `/ws` | Capture/replay lifecycle (`start`, `stop`, `pause`, `resume`, `status`, `flows`, `interfaces`, `predictions`) + real-time WS (`9` HTTP + `1` WS) | Optional Global Token on controls; Header OR `ws_ticket` pre-accept |
| `configs/api/cyberheal_v42_routes.py` | `/api/v1/incidents/correlate`, `/filter`, `/{id}/dossier`, `/approvals/{id}/execute`, `/audit/verify`, `/rlm/*`, `/netflow/*` | Normalized SQLite dossiers, JSON/CSV/MD/PDF exports, tamper-checked `/execute`, simulated `/rollback`, RLM review, NetFlow boundary (`16` routes) | Mandatory Operator Token on `/correlate`, `/execute`, `/rollback`, `/rlm/records/{id}/review` |
| `configs/api/incident_routes.py` | `/api/v1/incidents*`, `/api/v1/approvals*` | Incident CRUD, workflow status, approval create/approve/reject/cancel + audit queries (`12` routes) | Mandatory Operator Token on `/incidents` POST and `/approve`, `/reject`, `/cancel` |
| `configs/api/correlation_routes.py` | `/api/v1/correlation/*` | 6-signal analysis, case store, offline IOC & asset store inspection (`8` routes) | Read-only GET local; Optional Global Token on `/analyze`, `/events` |
| `configs/api/dashboard_routes.py` | `/api/v1/dashboard/*` | Unified UI aggregation for overview, traffic, topology, datasets, hosts, WM, agents, guardian, analytics, events, reports, notifications, health (`18` routes) | Localhost GET; Optional Global Token on `/probe` and notification read marks |
| `configs/api/research_routes.py` | `/api/v1/research/*` | Read-only Phase 4.3 artifacts (`/predictive-validation`, `/events`, `/baselines`, `/warnings`, `/ablations`, `/negative-controls`, `/claims`) (`7` routes) | Strictly read-only `GET` |

- **Verified OpenAPI / Inventory Count:** Exactly **`95` HTTP `(method, path)` pairs** across **`94` unique HTTP paths** (1 path `/api/v1/incidents` exposes both `GET` and `POST`), plus **`1` WebSocket endpoint** (`/api/v1/monitor/ws` streaming `26` `MonitoringEventType` values + `CLIENT_CONNECTED` server hello = `27` wire event types, max `32` concurrent clients, bounded `200`-item queue). Auth distribution across all `96` documented routes (`TRINETRA_BACKEND_API_INVENTORY.csv`): `61` Localhost read routes + `15` Mandatory Local Operator Token (`14` sensitive mutations + `/api/v1/auth/operator-verify`) + `19` Optional Global Token (`TRINETRA_LOCAL_AUTH_TOKEN`) + `1` WebSocket pre-accept gate.

---

## 3. Database Architecture (`src/shield_rca/cyberheal_db.py`)

Operational SQLite database (`artifacts/incidents/cyberheal.db`) uses `CyberHealDatabase` with `PRAGMA journal_mode = WAL`, `PRAGMA foreign_keys = ON`, `PRAGMA synchronous = NORMAL`, `PRAGMA busy_timeout = 5000`, `threading.RLock()`, and explicit `BEGIN IMMEDIATE` transactions. Schema migrations are tracked at `CURRENT_SCHEMA_VERSION = 2` (`V1`: core 11 tables; `V2`: composite indexes on `incidents(status, updated_ts)`, `incidents(severity, created_ts)`, `audit_events(incident_id, seq)`).

### Normalized SQLite Tables & Snapshot Row Counts (`13` Total SQLite Tables = `12` App Tables + `sqlite_sequence`)

| # | Table Name | Category | Verified Rows | Primary Role & Integrity Mechanisms |
| :-: | :--- | :--- | :-: | :--- |
| 1 | `incidents` | Domain (1/11) | 257 | Core incident state machine, `dedup_key` (5-min UTC bucket), severity, predicted stage, risk, outcome |
| 2 | `incident_evidence` | Domain (2/11) | 552 | Evidence polarity (`SUPPORTING`, `CONFLICTING`, `MISSING`, `CONTEXT`), `evidence_class`, `integrity_hash` |
| 3 | `agent_executions` | Domain (3/11) | 1,722 | Chronological per-agent `step_order`, `started_ts`/`ended_ts`, `duration_ms`, retries, decision reason |
| 4 | `response_proposals` | Domain (4/11) | 128 | 5-action typed proposals, `blast_radius_json`, rejected alternatives, SHA-256 `proposal_hash`, expiry |
| 5 | `guardian_decisions` | Domain (5/11) | 174 | 18-check safety results, final verdict (`ALLOW`/`REQUIRE_HUMAN`/`PROTECTED_ASSET`/etc.), non-bypass trace |
| 6 | `human_approvals` | Domain (6/11) | 234 | Atomic CAS status (`PENDING`/`APPROVED`/`REJECTED`/`CANCELLED`/`EXPIRED`), `proposal_hash`, `decided_by` |
| 7 | `response_executions` | Domain (7/11) | 42 | Isolated simulation execution records, **`idempotency_key UNIQUE`**, `state_before_json`, `state_after_json` |
| 8 | `verification_records` | Domain (8/11) | 39 | Pre/post metrics comparison, `threat_reduction_ratio`, `verification_status`, rollback flag |
| 9 | `audit_events` | Domain (9/11) | 801 | Append-only local SHA-256 hash chain (`prev_event_hash` -> `event_hash`, `GENESIS_HASH = 64*'0'`) |
| 10 | `reflective_learning_records` | Domain (10/11) | 266 | Deterministic prediction/action/verification quality evaluation + human research `review_status` |
| 11 | `replay_sessions` | Domain (11/11) | 6 | Offline PCAP replay session tracking, flow counts, packet counters |
| 12 | `schema_migrations` | Control (12/12) | 2 | Applied migration versions (`v1`, `v2`) & SHA-256 SQL checksums |
| 13 | `sqlite_sequence` | SQLite Internal | 1 | Tracks `AUTOINCREMENT` sequence for `audit_events.seq` |

- **Transactional Safety & Crash Recovery:** `transition_approval_status_atomic` prevents concurrent dual-approval races via `WHERE approval_id = ? AND authorization_status = ?`; `recover_in_flight_after_restart()` converts stale `SIMULATION_RUNNING`, `REMEDIATING`, `VERIFYING`, and `ROLLBACK_PENDING` incidents cleanly to `INTERRUPTED_BY_RESTART`; `create_backup()` / `restore_from_backup()` validate `PRAGMA integrity_check`, schema version, and `verify_audit_chain()` before accepting backups.

---

## 4. Security, Safety & Offline Runtime Boundaries

1. **Mandatory Token & Request Hardening (`configs/api/security.py`):**
   - `SecurityBoundaryMiddleware` injects `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, restrictive CSP (`Content-Security-Policy`), and `Cache-Control: no-store` on `/api/*`.
   - Constant-time `hmac.compare_digest` checks `X-TRINETRA-Token` / `Authorization: Bearer` against `TRINETRA_LOCAL_AUTH_TOKEN` or CSPRNG `.trinetra_operator_token` (`14` sensitive mutating routes + `/operator-verify` always require it -> `HTTP 401`; non-sensitive mutations enforce when `TRINETRA_LOCAL_AUTH_TOKEN` is set; WebSocket accepts header token or single-use `30s` max-`256` `ws_ticket`).
   - Upload validation bounds: `MAX_UPLOAD_BYTES = 25 MiB` (`413`), PCAP magic header inspection (`422`), `MAX_CSV_ROWS = 250,000`, `MAX_CSV_COLS = 512`, and `SAFE_PCAP_ROOTS` confinement (`403`/`400` on path traversal).
2. **Non-Bypassable Safety Control Plane (`SAFE_MODE=True`):**
   - `GuardianSafetyEngine` (`18` checks) cannot be bypassed by API callers, orchestrator, or operators (`PermissionError` -> `HTTP 403`).
   - `SafeRemediationExecutor` refuses live OS execution unless explicit `TRINETRA_ALLOW_LIVE_REMEDIATION="I_ACKNOWLEDGE_LIVE_FIREWALL_MUTATION"` AND both `SAFE_MODE` and `CYBERHEAL_SAFE_MODE` are `False`.
   - `OmiumTracer` (`configs/api/tracing.py`) stays strictly offline (writes local JSON under `TRINETRA_TRACE_DIR`) unless `TRINETRA_ENABLE_OMIUM_CLOUD=true`, `TRINETRA_OFFLINE_ONLY=false`, and `OMIUM_API_KEY` is provided.
3. **Offline Dataset Resolution & Test Isolation:**
   - [config_paths.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/config_paths.py) resolves `CIC-IDS2017`, `CSE-CIC-IDS2018`, and `CTU-13` via env overrides (`TRINETRA_EXTERNAL_DATA_DIR`, `TRINETRA_CICIDS2017_ZIP`, `TRINETRA_CICIDS2018_DIR`, `TRINETRA_CTU13_DIR`, `TRINETRA_CTU13_ZIP`) with safe local fallbacks.
   - [conftest.py](file:///D:/TRINETRA/TRINETRA-main/tests/conftest.py) redirects 10 state paths to temporary per-session pytest directories and aborts if `TRINETRA_DB_PATH` resolves to live `artifacts/incidents/cyberheal.db`.
   - [start_trinetra.ps1](file:///D:/TRINETRA/TRINETRA-main/start_trinetra.ps1) validates Python `3.12.10`, Node `v24.15.0`, all `4` protected checkpoint/scaler SHA-256 digests, SQLite schema `v>=2` & audit chain, dataset paths, and loopback ports (`8000`, `5173`) before startup.
