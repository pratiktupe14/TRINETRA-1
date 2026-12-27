# TRINETRA — Phase 6.4 Scientific Integrity, Lineage & Causality Audit Report

**Phase:** 6.4 — Advanced Risk Intelligence, Multi-Model Threat Fusion, Probability Calibration and Decision Intelligence  
**Scope:** Independent scientific integrity audit prior to training Candidate F fusion models (`SAFE_MODE=True`, Candidates C/D/E/F `UNPROMOTED`).  
**Verification Sources:** `D:\TRINETRA\phase6_4_cache\audit_results.json`, `scripts/prepare_phase6_3_splits.py`, `scripts/run_phase6_3_pipeline.py`, `artifacts/world_model/candidates/candidate_e/E1_cic17_fusion/training_summary.json`, `src/shield_rca/world_model/probability_calibration.py`.

---

## 1. Dataset Partition Disjointness Audit

An exact anchor-index intersection check (`np.intersect1d`) was executed across all materialized splits in `D:\TRINETRA\phase6_3_prepared`:

| Dataset Bundle | Audited Splits (Anchor Counts) | Exact Overlap Count | Disjointness Verdict |
|---|---|---:|---|
| **`d2_cse18`** (`CSE-CIC-IDS2018`, 280-D) | `tr` (2,835), `val_es` (1,432), `calib` (1,085), `known_test_dev` (1,810), `unseen_test_dev` (3,287) | **0** | **PASSED** (`zero_overlap_verified = true`) |
| **`d3_domain_sep`** (Joint 280-D) | `tr_17` (198,036), `tr_18` (2,835), `val_es_17` (21,130), `val_es_18` (1,432), `calib_17` (21,029), `calib_18` (1,085), `test_17_dev` (42,369), `ktest_18_dev` (1,810), `utest_18_dev` (3,287) | **0** | **PASSED** (`zero_overlap_verified = true`) |
| **`d4_ctu13`** (`CTU-13`, Native 65-D) | `tr` (7,464), `val_es` (3,933), `calib` (491), `known_test_dev` (1,241), `unseen_test_dev` (167), `fresh_murlo` (2,325) | **0** | **PASSED** (`zero_overlap_verified = true`) |
| **`d1_cic17`** (`CIC-IDS2017`, 280-D) | `tr` (198,036), `val_es` (21,130), `calib` (21,029), `known_test_dev` (42,369), `unseen_test_dev` (47,935), `benign_neg_ctrl` (7,936) | **Non-zero** (see below) | **PARTIAL OVERLAP IDENTIFIED** |

### Disclosed Finding on `d1_cic17` Overlaps
Inspection of `scripts/prepare_phase6_3_splits.py` (lines 139–163) and `audit_results.json` confirms:
1. **`unseen_anc_dev` (`47,935` anchors)** was inherited from Phase 6.2 Protocol C (`d1_cic17/unseen_anc.npy`), which holds out an attack family across full days rather than separating chronologically from Protocol A (`tr_anc`). Consequently, **`33,546` anchors in `unseen_test_dev` overlap `tr`**, `3,572` overlap `val_es`, `3,547` overlap `calib`, and `7,172` overlap `known_test_dev`.
2. **`benign_neg_ctrl` (`7,936` anchors)** was sliced from `CIC17_Monday-WorkingHours` rows `[v0, v1]` — the exact same range partitioned into `val_es` (`3,962` overlap) and `calib` (`3,949` overlap).
3. **Mitigation:** In Phase 6.4, `cic17_known_test` (`test_anc_dev`, strictly **0** overlap with `tr`, `val_es`, `calib`) is the only unexposed chronological `CIC-IDS2017` test benchmark; `cic17_unseen_test` and `cic17_benign_ctrl` are explicitly flagged as **previously exposed to Protocol A splits** and are never claimed as fresh holdouts. All previously inspected Phase 6.2/6.3 test splits (`*_dev`) remain classified as **development benchmarks**, not virgin test sets.

---

## 2. Model & Checkpoint Lineage Audit

### 2.1 `CTU-13 Scenario 8 (Murlo)` Historical Exposure
- **Raw corpus:** `2,954,230` raw NetFlow records -> `1,929` botnet/mixed temporal windows (`2,325` evaluation anchors in `fresh_murlo_anc.npy`).
- **Phase 6.2 (`D4_ctu13_65d`):** **EXPOSED** during Phase 6.2 multi-scenario `CTU-13` training (`exposed_in_phase6_2_D4 = true`).
- **Phase 6.3 (`E3_wbce_ctu13`, `E3_focal_ctu13`, `HistGBDT_CTU13`):** **EXCLUDED** from training, validation, and calibration (`exposed_in_phase6_3_E3 = false`).
- **Phase 6.4 (`Candidate F1–F3`):** **EXCLUDED** from fusion fitting and calibration (`exposed_in_phase6_4_Candidate_F_training = false`).
- **Scientific Rule:** `Scenario 8 (Murlo)` is classified strictly as **`HELD_OUT_FOR_E3_AND_F_ONLY__PREVIOUSLY_EXPOSED_TO_D4`** — never claimed as untouched globally across all TRINETRA checkpoints. Note that `Candidate F` on Domain B takes `E3_wbce_ctu13`, `HistGBDT_CTU13`, and `D4` forecast anomaly magnitude (`||D4(x) - z_t||`); because `D4` saw Scenario 8 during Phase 6.2 forecasting training, only `E3` and `HistGBDT` are strictly Scenario-8 naive.

### 2.2 `E1_cic17_fusion` Zero-Shot CSE-18 Hazard Score Audit
- Inspection of `E1_cic17_fusion/training_summary.json` shows **`val_hazard == 0.0` across all 12 training epochs** (`[0.0] * 12`).
- Because `CIC-IDS2017` lacks authentic synchronized wall-clock flow timestamps, `elig_hazard_multi == False` on 100% of `E1` batches, so `E1`'s `hazard_head` received **zero supervised hazard gradients**.
- Therefore, `E1`'s previously observed `0.6801` `ZeroShot_CSE18` ROC-AUC arises from its trained causal trajectory encoder + untouched random linear initialization of `hazard_head` (which also explains its `0.8522` raw ECE).
- **Scientific Rule:** `E1` pre-onset outputs MUST be treated as **anomaly-coupled proxy scores**, never as calibrated supervised hazard probabilities, and `hazard_head_valid` is masked to `0.0` for `CIC-IDS2017` inside Candidate F.

### 2.3 Backbone vs Calibration Separation
- In `Candidate F`, frozen deep experts (`D1–D4`, `E1–E3`) were trained strictly on `tr` with early stopping on `val_es`.
- Statistical baselines (`HistGBDT`) were fit strictly on `tr`.
- `Candidate F` fusion learners (`F1`, `F2_LogReg`, `F2_GBDT`, `F3_MoE`) and probability calibrators (`Temperature`, `Platt`, `Isotonic`, `DomainSpecific`) are fit **exclusively on `calib` splits**, strictly disjoint from `tr`, `val_es`, `known_test_dev`, `unseen_test_dev`, and `fresh_murlo`.

---

## 3. Causal Conformal Prediction (ACI) Session-Boundary & Delayed-Target Fix

### Vulnerability Found in Phase 6.3 Legacy ACI
In `src/shield_rca/world_model/conformal_calibration.py`, `evaluate_adaptive_conformal_timeseries()`:
1. Concatenates multiple test sessions (e.g., distinct days or CTU-13 scenarios) without resetting `alpha_t` or the rolling residual buffer `buf`, allowing variance regimes from Day $A$ to shift intervals on Day $B$.
2. Assumes immediate `k=1` error revelation rather than enforcing general horizon maturity `t + delay`.

### Phase 6.4 Causal Correction Implemented
Implemented `evaluate_causal_aci_with_resets()` in `src/shield_rca/world_model/probability_calibration.py`:
- **Strict Session Reset:** Resets `alpha_t = alpha`, rolling error buffer `buf`, and pending delayed predictions whenever `session_ids[t]` changes.
- **Horizon-Delayed Revelation:** Prediction errors for horizon step `k` at time `t` are held in a pending queue and revealed ONLY at step `t + k` within the *same* session (`causal_zero_future_leakage = True`).
- **Verified Benchmark (2-Session Distribution Shift, $\sigma=2.5 \to \sigma=0.8$, $\alpha=0.10$, 3,840 observations):**
  - Legacy non-reset ACI coverage: `0.9357` (zero resets).
  - Causal session-reset ACI (`k=1` delay): **`0.939063`** coverage, `mean_width=6.792262`, **`1` clean session reset**.
  - Causal session-reset ACI (`k=5` delayed revelation): **`0.939063`** coverage, `mean_width=6.871178`, **`1` clean session reset**.
