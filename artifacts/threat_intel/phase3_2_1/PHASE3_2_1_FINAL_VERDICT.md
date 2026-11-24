# TRINETRA Phase 3.2.1: Final Scientific & Governance Verdict

**Project:** TRINETRA — Predictive Autonomous Cyber Defence System  
**SIH Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Phase:** 3.2.1 — Benchmark Integrity, Class Coverage & Detection Behaviour Audit  
**Governance Authority:** Independent Senior ML Architect, Cybersecurity Auditor & Forensic Validation Team  
**Evaluation Mode:** Isolated Read-Only Forensic Audit  
**Safety Status:** `SAFE_MODE=True` (Strictly Enforced)  
**Date of Determination:** 2026-11-24  

---

## 1. Formal Governance Determination

### **OFFICIAL VERDICT: FAIL — BENCHMARK INTEGRITY AND OPERATIONAL DETECTION UNVALIDATED**
*(Candidate C Status: Offline Research Candidate Preserved; Live Production Promotion Strictly Prohibited)*

---

## 2. Granular Dimension-by-Dimension Determinations

| Audit Dimension | Determination | Justification & Empirical Evidence |
| :--- | :---: | :--- |
| **1. Software Implementation** | **PASS** | `src/shield_rca/evaluation/` is cleanly decomposed into modules (`dataset_loader`, `schema_validator`, `split_manager`, `schema_registry`). All 12 automated unit/regression tests passed (100% pass rate in 34.85s). Relative scale floors prevent division-by-zero artifacts. Baseline contamination protection (20/20 samples excluded) and deterministic snapshot rollback were verified. |
| **2. Benchmark Integrity** | **FAIL** | Raw continuous score arrays and sample-level binary prediction arrays were discarded at execution time, preventing independent artifact reproduction. The inference runner passed unnormalized raw feature means ($> 50$) into normalized residual slots ($[0, 1]$) and hardcoded a single dummy IP (`"192.168.10.50"`), triggering perpetual temporal persistence. This forced Config 8 into an **Always-Positive collapse ($FPR = 100\%$)** and Config 9 into an **Always-Negative collapse ($TPR = 0\%$)**. |
| **3. Detection Effectiveness** | **FAIL** | Phase 3.2 demonstrated **zero empirical attack discrimination**. Config 8's 10.54% precision on Friday Botnet was an algebraic reflection of dataset prevalence ($403 / 3,822$), not predictive skill. Config 8's 99.75% F1 score on CTU-13 Scenario 10 was an artifact of extreme class imbalance (99.50% prevalence), where guessing positive on all samples achieves 99.75% F1 while misclassifying 100% of benign flows. |
| **4. Dataset & Split Hygiene** | **FAIL** | Slicing 30,000 flows of CTU-13 Scenario 10 during peak attack activity yielded a holdout test partition with 597 attacks and only 3 benign samples, rendering false positive evaluation statistically invalid ($N_{\text{neg}}=3$). On Thursday Infiltration, all 36 attacks took place early in the file; the 60/20/20 chronological test partition contained **zero attack flows**, making recall and AUC mathematically undefined. |
| **5. Negative Control Design** | **FAIL** | The label permutation test was mathematically flawed: an always-positive predictor algebraically yields precision equal to dataset prevalence under any label permutation. Phase 3.2 misinterpreted this mathematical certainty as proof of zero data leakage. |
| **6. Production Readiness** | **FAIL** | Under realistic enterprise base rates ($0.1\%$ to $5.0\%$), Config 8 generates 95,000 to 99,900 false alarms per 100,000 flows. Standalone automated alerting or blocking would immediately overwhelm any Security Operations Center (SOC). |

---

## 3. Cryptographic Checkpoint Status (Gate A)

All cryptographic invariants remain preserved and bit-identical under strict read-only execution:
- **Production World Model** (`artifacts/world_model/best_model.pt`):  
  SHA-256: `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4` (**BIT-IDENTICAL**)
- **Candidate C Checkpoint** (`candidate_model.pt`):  
  SHA-256: `77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592` (**BIT-IDENTICAL**)
- **Candidate C Scaler** (`state_scaler.joblib`):  
  SHA-256: `91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e` (**BIT-IDENTICAL**)

---

## 4. Operational Directives & Prerequisites for Phase 3.3

1. **Promotion & Shadow Deployment:**
   - Promotion of Candidate C to production remains **STRICTLY PROHIBITED**.
   - Live shadow telemetry deployment remains **STRICTLY PROHIBITED**.
2. **Mandatory Software Corrections for Future Benchmark Harness:**
   - Correct `inference_runner.py`: Pass normalized residuals ($[0, 1]$) computed by Candidate C or a fitted scaler into `aggregate_residual`, never raw feature means.
   - Remove hardcoded IP `"192.168.10.50"`: Derive entity IP keys from authentic network flow headers (`SrcAddr` / `DstAddr`) so temporal persistence reflects genuine per-host behavior.
   - Serialize raw continuous scores and binary predictions to `.npy` or `.parquet` alongside sample IDs.
3. **Mandatory Data Partitioning Corrections:**
   - Never evaluate on holdout partitions with zero attack instances (Thursday Infiltration). Implement cross-day or event-centered partitioning.
   - For CTU-13 Scenario 10, evaluate on representative full-session or stratified-window samples to maintain adequate negative sample sizes ($N_{\text{neg}} \ge 1,000$).
4. **Mandatory Negative Control Implementation:**
   - Enforce automated assertions that abort the evaluation if balanced accuracy collapses to $50.0\%$ with $FPR = 100.0\%$.
