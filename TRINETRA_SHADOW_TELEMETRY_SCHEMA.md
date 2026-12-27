# TRINETRA — Shadow Telemetry Schema

**Implementation:** `src/shield_rca/world_model/shadow_telemetry_store.py`  
**Storage Path:** `artifacts/shadow_intelligence/shadow_telemetry.db` (or `TRINETRA_SHADOW_DB_PATH` in isolated test harnesses).  
**Isolation Enforced:** `_assert_isolated_shadow_db()` explicitly raises `PermissionError` if `cyberheal.db` is ever supplied.  
**SQLite Mode:** WAL (`PRAGMA journal_mode=WAL;`), bounded FIFO retention (`max_rows = 5000`).

---

## 1. Table `shadow_predictions`

| Column | SQL Type | Purpose / Invariant |
|---|---|---|
| `seq` | `INTEGER PRIMARY KEY AUTOINCREMENT` | Monotonic sequence number for deterministic pagination & FIFO retention pruning. |
| `prediction_id` | `TEXT UNIQUE NOT NULL` | Unique identifier (`SHD-PRED-...`). |
| `replay_session_id` | `TEXT NOT NULL` | Replay or evaluation session identifier (`val_replay_*`, `pcap_replay_*`, etc.). |
| `source_dataset` | `TEXT NOT NULL` | Originating dataset slice or PCAP filename. |
| `domain` | `TEXT NOT NULL` | Validated domain (`cse18`, `ctu13`, `cic17`, `pcap_280d`). |
| `observation_ts` | `REAL` | Genuine observation timestamp when available; `NULL` when absent. |
| `model_id` | `TEXT NOT NULL` | Primary research model + fusion tag (e.g., `E2_domain_aware_joint_ep1+F3_MoE`). |
| `model_sha256` | `TEXT` | Verified checkpoint SHA-256 checksum recorded at inference time. |
| `scaler_version` | `TEXT` | Preprocessing/domain schema contract tag (`v2_280d_symlog`, `ctu13_native_65d`). |
| `feature_schema_version` | `TEXT NOT NULL` | Canonical feature representation identifier. |
| `current_attack_prob` | `REAL` | Calibrated current-attack probability. |
| `hazard_30s` .. `hazard_300s` | `REAL` | Multi-horizon pre-onset probabilities when wall-clock timestamps exist; `NULL` otherwise. |
| `forecast_score` | `REAL` | Prediction-time causal excursion magnitude $\lVert \hat{\mu}_{t+1|t} - z_t \rVert_1$. |
| `causal_hist_residual` | `REAL` | Matured historical error $\lVert z_t - \hat{\mu}_{t|t-1} \rVert_1$ from previous step in same session. |
| `uncertainty` | `REAL` | Mean predicted aleatoric uncertainty $\sigma$. |
| `interval_low_mean`, `interval_high_mean` | `REAL` | Mean prediction interval bounds ($\bar{\mu} \pm 1.645\bar{\sigma}$). |
| `operational_risk` | `REAL` | Separated composite operational risk score (distinct from anomaly magnitude). |
| `evidence_reliability` | `REAL` | Data completeness, compatibility, agreement, and uncertainty score $\in [0, 1]$. |
| `model_disagreement` | `REAL` | Standard deviation computed strictly across valid enabled experts. |
| `alert_recommendation` | `TEXT NOT NULL` | One of `Normal`, `Observe`, `Investigate`, `Elevated risk`, `High-risk warning`, `Insufficient evidence`. |
| `abstention_status` | `INTEGER NOT NULL` | `1` if abstained (`Insufficient evidence`), `0` otherwise. |
| `abstention_reason` | `TEXT` | Machine-readable triggers (missingness, disagreement, OOD uncertainty, domain incompatibility). |
| `latency_ms` | `REAL NOT NULL` | End-to-end shadow evaluation wall-clock latency in milliseconds. |
| `evaluation_status` | `TEXT NOT NULL` | Status (`OK_RESEARCH_ONLY`, `PAUSED_RESOURCE_GUARD`, `EVALUATION_REJECTED`, etc.). |
| `explanation_json` | `TEXT NOT NULL` | Deterministic JSON of contributing models, feature groups, deltas, and limitations. |
| `payload_sha256` | `TEXT NOT NULL` | SHA-256 digest of immutable prediction record payload. |
| `created_ts`, `created_at_utc` | `REAL`, `TEXT` | Persistent wall-clock epoch and ISO-8601 UTC timestamp. |

---

## 2. Table `shadow_control_events`

| Column | SQL Type | Purpose |
|---|---|---|
| `seq` | `INTEGER PRIMARY KEY AUTOINCREMENT` | Strictly monotonic event counter. |
| `event_id` | `TEXT UNIQUE NOT NULL` | `SHD-CTL-...` unique identifier. |
| `event_type` | `TEXT NOT NULL` | `SHADOW_ENABLED`, `SHADOW_DISABLED`, `EMERGENCY_SHADOW_SHUTDOWN`, `EMERGENCY_LOCK_CLEARED`, `COMPATIBILITY_OR_INTEGRITY_REJECTED`. |
| `actor`, `reason` | `TEXT NOT NULL` | Invoking principal and human/system rationale. |
| `details_json` | `TEXT NOT NULL` | Canonical JSON context (e.g. `dropped_queued_items`, `domain`). |
| `prev_hash`, `event_hash` | `TEXT NOT NULL` | Cryptographic SHA-256 hash chain linking sequential control decisions (`GENESIS_HASH` = `0*64`). |
| `created_ts`, `created_at_utc` | `REAL`, `TEXT` | Event timestamps. |
