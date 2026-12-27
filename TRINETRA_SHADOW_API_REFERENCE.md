# TRINETRA — Shadow Intelligence API Reference

**Router:** `configs/api/shadow_routes.py` (`prefix="/api/v1/shadow"`, mounted in `configs/api/main.py`)  
**Security Enforcement:** `configs/api/security.py` (`SecurityBoundaryMiddleware` + `verify_sensitive_operator_token` using `X-TRINETRA-Token` or `Authorization: Bearer <token>`).

---

## 1. Read-Only Research & Telemetry Endpoints

| Method | Path | Auth Required | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/shadow/registry` | No | Full `ResearchModelRegistry` inventory, SHA-256 checksums, dimensions, horizons, limitations & promotion status. |
| `GET` | `/api/v1/shadow/status` | No | Live shadow status (`enabled`, `emergency_locked`, queue size, loaded LRU models, `safe_mode_enforced`, p50/p95/p99 latency). |
| `GET` | `/api/v1/shadow/health` | No | Worker health, RAM/CPU/CUDA headroom, error/compatibility counters, `shadow_telemetry.db` row/retention counts. |
| `GET` | `/api/v1/shadow/predictions` | No | Paginated predictions (`limit<=200`, `offset`, `domain`, `replay_session_id`, `abstained_only`). |
| `GET` | `/api/v1/shadow/trajectories` | No | Chronological trajectory series (`replay_session_id`, `limit<=300`) for risk, uncertainty, and disagreement charting. |
| `GET` | `/api/v1/shadow/sessions` | No | Session-level replay summaries grouped by `replay_session_id`, `source_dataset`, and `domain`. |
| `GET` | `/api/v1/shadow/control-events` | No | Hash-linked enable/disable/emergency-shutdown & compatibility-rejection audit trail. |
| `GET` | `/api/v1/shadow/comparisons` | No | Phase 6.4/6.5 `F1–F3`, `E1–E3`, `D1–D4`, and `HistGBDT` ROC-AUC/PR-AUC/ECE/Brier/event KPIs + scientific provenance disclosures. |
| `GET` | `/api/v1/shadow/calibration` | No | Calibration method benchmark (`Temperature`, `Platt`, `Isotonic`, `F3_MoE`) + Causal ACI session-reset verification. |
| `GET` | `/api/v1/shadow/offline-simulations` | No | Isolated offline CyberHeal decision simulation scenarios (`ISOLATED_SIMULATION_ONLY`, `SAFE_MODE=True`). |

---

## 2. Authenticated Export & Control Endpoints (`HTTP 401` Without Valid Local Operator Token)

| Method | Path | Auth Required | Validation & Safety Behavior |
|---|---|---|---|
| `GET` | `/api/v1/shadow/export` | **YES (`401` if missing)** | Bounded telemetry export (`fmt=json|csv`, `limit<=500`, optional `domain`); zero arbitrary path parameters. |
| `POST` | `/api/v1/shadow/enable` | **YES (`401` if missing)** | Enables shadow mode for offline replay; returns `409 Conflict` if locked by emergency shutdown. |
| `POST` | `/api/v1/shadow/disable` | **YES (`401` if missing)** | Disables shadow evaluation, drains pending queue, records immutable control event. |
| `POST` | `/api/v1/shadow/emergency-shutdown` | **YES (`401` if missing)** | Locks shadow execution, drains queue, unloads cached checkpoints, records hash-chained shutdown event. |
| `POST` | `/api/v1/shadow/clear-emergency` | **YES (`401` if missing)** | Clears emergency lock while keeping shadow disabled until explicit `/enable`. |
| `POST` | `/api/v1/shadow/evaluate` | **YES (`401` if missing)** | Validates bounded telemetry sequence (`1..16` steps), domain, finite floats; returns `409` if disabled, `422` on incompatibility. |
| `POST` | `/api/v1/shadow/replay-dataset` | **YES (`401` if missing)** | Replays bounded slices (`1..40` windows) from local materialized `CSE-18`, `CTU-13`, or `CIC-17` benchmarks into shadow telemetry. |
