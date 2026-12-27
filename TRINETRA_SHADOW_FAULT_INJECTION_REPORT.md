# TRINETRA — Shadow Fault Injection Report

**Phase:** 6.5 — Controlled Shadow Intelligence Integration  
**Test Suite:** `tests/test_phase6_5_shadow_and_faults.py` (`5 passed` in initial unit+fault run; integrated in full regression run)  
**Scope:** Deterministic fault-injection validation of `ResearchModelRegistry`, `ShadowTelemetryStore`, `ShadowIntelligenceService`, and `/api/v1/shadow/*` security gates.

---

## 1. Fault Injection Matrix (17 Verified Cases)

| # | Fault Scenario | Injection Mechanism | Expected System Behavior | Observed Outcome |
|---|---|---|---|---|
| 1 | Missing checkpoint file | Unavailable/tampered path via `verify_integrity()` | Raise `ArtifactIntegrityError` cleanly | **PASS** |
| 2 | Corrupted checkpoint SHA-256 mismatch | Corrupt bytes written to mock checkpoint in `tmp_path` | Return `EVALUATION_REJECTED`, record immutable control event | **PASS** |
| 3 | Missing / invalid scaler artifact | Missing `scaler_path` in registry entry during integrity check | Raise `ArtifactIntegrityError` cleanly | **PASS** |
| 4 | Wrong feature dimension (`65-D` sent to `cse18` 280-D route) | `np.zeros((8, 65))` evaluated under `domain="cse18"` | `EVALUATION_REJECTED`, `compatibility_failures += 1` | **PASS** |
| 5 | Unsupported traffic domain | `domain="unknown_net"` submitted | `EVALUATION_REJECTED`, zero crash | **PASS** |
| 6 | Corrupt non-finite telemetry (`NaN` / `Inf`) | `arr_nan[3, 10] = np.nan` in 280-D input sequence | `EVALUATION_ERROR`, `abstention_status=True`, zero DB poison | **PASS** |
| 7 | Missing wall-clock timestamps (`observation_ts=None`) | Evaluate `cse18` with `observation_ts=None` | `OK_RESEARCH_ONLY` with `hazard_status=UNSUPPORTED_NO_WALLCLOCK_TIMESTAMPS`, `hazard_30s..300s=None` (never fabricated) | **PASS** |
| 8 | Inference timeout exceeded | `inference_timeout_s=1e-7` wall-clock deadline | Abort with `EVALUATION_ERROR` + `Insufficient evidence` | **PASS** |
| 9 | Low available system RAM guard | `_simulated_resource_override={"ram_free_gb": 0.10}` (< `0.40 GB` guard) | Pause cleanly (`PAUSED_RESOURCE_GUARD`), also triggered live on host during `cic17_known_test` (13 windows paused at `0.40 GB`) | **PASS** |
| 10 | Simulated GPU unavailable guard | `_simulated_resource_override={"gpu_ok": False}` | Safe resource guard handling with CPU-first fallback | **PASS** |
| 11 | Full shadow async queue backpressure | `max_queue_size=2` filled with stopped worker + `observe_replay_window_nonblocking` | Return `False`, increment `dropped_queue_full`, zero caller blocking | **PASS** |
| 12 | Severe feature missingness (`obs_mask = 0.0`) | All-zero observation mask (`8 x 280`) | `abstention_status=True`, `alert_recommendation="Insufficient evidence"` | **PASS** |
| 13 | Operational DB write attempt from shadow store | Instantiate `ShadowTelemetryStore(db_path="artifacts/incidents/cyberheal.db")` | Immediately raise `PermissionError("ISOLATION VIOLATION...")` | **PASS** |
| 14 | Compatibility rejection on `require_wallclock_horizons` (`E1`) | `validate_compatibility("E1_cic17_fusion", ..., require_wallclock_horizons=True)` | Raise `ModelCompatibilityError` | **PASS** |
| 15 | Unauthorized mutating / export API requests | Unauthenticated `POST /enable`, `/emergency-shutdown`, `/evaluate`, `GET /export` | Return `HTTP 401 Unauthorized` | **PASS** |
| 16 | Disabled / emergency-locked evaluation | `POST /api/v1/shadow/evaluate` after `disable` or `emergency_shutdown` | Return `HTTP 409 Conflict` (`ShadowServiceError`), unload cached checkpoints | **PASS** |
| 17 | Concurrent multi-domain inference isolation | Concurrent threads scoring `cse18` (280-D) & `ctu13` (65-D) | Zero thread exceptions, clean session isolation, LRU cap preserved | **PASS** |

---

## 2. Live Host Resource Guard Observation

During `scripts/run_phase6_5_validation.py` (`120` replayed windows across `CSE-18`, `CTU-13`, and `CIC-17`), system free physical RAM dipped to the `0.40 GB` threshold during the 4th slice (`cic17_known_test`). `ShadowIntelligenceService._check_resources()` automatically paused `13/30` remaining windows with `PAUSED_RESOURCE_GUARD` (`"Low RAM resource guard triggered (0.40 GB < 0.40 GB)"`), preventing OS swap starvation and preserving process RSS stability (`347.22 MB -> 367.48 MB`, `+20.27 MB`).
