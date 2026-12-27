# TRINETRA Phase 6.6.2 — Flow Numerical Stability Report

**Module Scope:** `src/shield_rca/telemetry/flow_features.py`, `src/shield_rca/streaming/realtime_flow_aggregator.py`, `src/shield_rca/streaming/temporal_window_engine.py`, `src/shield_rca/network_state/state_encoder.py`

---

## 1. Root Cause Analysis

In `extract_flow_features` (`src/shield_rca/telemetry/flow_features.py`), legacy rate calculations clamped zero-duration flows via `_EPS = 1e-9` microseconds before converting to seconds (`dur_us / 1e6`), producing an effective denominator of `1e-15 s`:

- Single-packet 136-byte flow (`dur_us = 0.0`): `flow_bytes_s = 136 / 1e-15 = 1.36e17`–`1.36e18 B/s` (exact observed audit: `1,360,000,000,000.0 B/s` at sub-ns boundary).
- When passed unscaled or prior to `symlog`, single-packet DNS/ICMP/QUIC bursts generated extreme feature outliers (`z >> 12`) in `bytes_per_s` and `pkts_per_s`.

---

## 2. Stabilized Implementation & Production Isolation

1. **Duration Floor:** Added `MIN_STABLE_FLOW_DURATION_US = 1.0` (`MIN_STABLE_FLOW_DURATION_S = 1e-6`) and optional keyword parameter `min_duration_us: float | None = None` to `extract_flow_features`.
2. **Helper Utility:** Added `stabilize_flow_feature_dict(features)` to bound zero/sub-microsecond rate ratios (`flow_bytes_per_s_stabilized`, `flow_duration_us_stabilized`, finite `nan_to_num` sanitization).
3. **Dual-Path Isolation:**
   - **Production Path (`CompletedFlow.canonical_vector`, `NetworkState.state_vector`):** Retains default `min_duration_us=None` so existing Production `best_model.pt` and `state_scaler.joblib` inputs remain **byte-identical**.
   - **Experimental Shadow Path (`CompletedFlow.experimental_vector`, `NetworkState.experimental_state_vector`):** Uses `min_duration_us=MIN_STABLE_FLOW_DURATION_US` (`1.0 us`) and forwards exclusively to `ShadowIntelligenceService.observe_replay_window_nonblocking`.

---

## 3. Empirical Audit Results (`TRINETRA_OOD_AND_UNCERTAINTY_VALIDATION.json`)

| Synthetic / Recorded Stress Case | Legacy `flow_bytes_s` | Stabilized `flow_bytes_s` (`1 us` floor) | Production 50 ms Normal Diff |
|---|---:|---:|---:|
| Single-packet flow (`0.0 us` duration) | `1,360,000,000,000.0` (`1.36e12`) | `1,360,000,000.0` (`1.36e9`) | Unaffected |
| Sub-microsecond flow (`< 1.0 us`) | `1,420,000,000,000.0` (`1.42e12`) | `1,420,000,000.0` (`1.42e9`) | Unaffected |
| Normal 50 ms flow (`50,000 us`) | `28,400.03` | `28,400.03` | `0.0` (exact match) |

Verified Production Output Invariance across live replay comparison: `production_invariance_max_abs_diff = 0.0`, and unit test `test_zero_duration_and_extreme_flow_rate_stabilization` passes (`6/6`).
