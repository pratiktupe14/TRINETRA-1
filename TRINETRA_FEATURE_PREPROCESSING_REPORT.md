# TRINETRA — Phase 6.1.2 Feature Preprocessing v2.0 & Provenance Report

**Schema Version:** `2.0.0-research`  
**Implementation:** [memmap_streaming.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/forecasting_research/memmap_streaming.py)  
**Verified Metrics Source:** [TRINETRA_DATA_LEAKAGE_AUDIT.json](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_DATA_LEAKAGE_AUDIT.json)

---

## 1. Preserved Canonical Schemas (Zero Breaking Changes)

| Domain | Representation | Source Adapter / Builder | World Model `best_model.pt` Compatible |
|---|---|---|---|
| **Domain A** | `78-D` Canonical Flow -> **`280-D`** Network State (`150 + 48 + 66 + 6 + 10`) | `CicIds2017Adapter`, `load_cse_cic_ids2018_causal_bins`, `NetworkStateEncoder` | `True` (shared `280-D` contract) |
| **Domain B (Flow/Host)** | `14-D` Argus NetFlow -> **`31-D`** Behavioral Features | `NetFlowFeatureExtractor`, `NativeNetFlowPipeline` | **`False` (Strictly Isolated)** |
| **Domain B (Temporal Bins)** | `14-D` Argus NetFlow -> **`65-D`** 30s Causal Bins (`31 mean + 31 max + 3 macro`) | `load_ctu13_scenario_causal_bins` | **`False` (Strictly Isolated)** |

`MemmapStateStore` explicitly rejects constructing a `280-D` store under a `CTU13*` domain name (`ValueError`).

---

## 2. Numerical & Causal Preprocessing Pipeline (`ResearchFeaturePreprocessorV2`)

1. **NaN / Infinity & Finite Bounds Guard:**
   - Before transformation, `nan_to_num(nan=0.0, posinf=1e12, neginf=-1e12)` and `clip(-1e12, 1e12)` sanitize raw sensor/CICFlowMeter extremes (`F275/F276` up to `1.18e8` IAT or `-1` placeholder flow durations).
2. **Monotonic `symlog` Compression:**
   $$\tilde{x} = \text{sign}(x) \ln(1 + |x|)$$
   Compresses `10^8`-scale heavy-tailed counters while preserving exact zero and directional sign for `*_delta` / `*_trend` features.
3. **Train-Only Masked Welford Standardization:**
   - `partial_fit(x_train, mask_train)` accumulates running count, mean, and second central moment (`M2`) **strictly on observed entries (`mask > 0.5`) within training splits**.
   - Validated on bounded Domain A (`6,998` train rows) and Domain B (`122` train rows), serialized cleanly to JSON (`save` / `load`) before transforming validation and test partitions.
4. **Constant-Feature & Missingness Handling:**
   - Columns with zero variance (`std < 1e-6`) or `count <= 1` are flagged in `constant_mask_` with safe unit scale `scale_ = 1.0` (`40` constant dims caught safely in bounded Domain A smoke; `10` in Domain B smoke).
   - After `(symlog(x) - mean) / scale`, features with `mask == 0.0` are zeroed out cleanly and the binary observability `mask_seq` tensor is passed alongside `x_seq` so downstream encoders distinguish measured zeros from missing fields.
5. **Collector Provenance & Protocol Uncertainty Vector (`4-D`):**
   - `[collector_norm, log1p(dt_bin_sec), obs_ratio, protocol_known_fraction]` accompanies every context window:
     - `CIC-IDS2017` (`collector_id=1`, `dt_bin_sec=0.0`, `protocol_known_fraction=0.65`, endpoint observability mask `0.5` where `Src IP`/`Src Port`/unknown protocol uncertainty exists).
     - `CSE-CIC-IDS2018` (`collector_id=2`, `dt_bin_sec=30.0`, `protocol_known_fraction=1.0`).
     - `CTU-13` (`collector_id=3`, `dt_bin_sec=30.0`, `protocol_known_fraction=1.0`).

---

## 3. Bounded Verification Summary

- Finite check across all transformed Domain A `(20492, 280)` and Domain B `(183, 65)` tensors: **100% finite** (`0` NaNs, `0` Infs).
- `ResearchFeaturePreprocessorV2` save/load JSON roundtrip + masked unit-scale unit test passed in [test_phase6_1_2_foundation.py](file:///D:/TRINETRA/TRINETRA-main/tests/test_phase6_1_2_foundation.py).

