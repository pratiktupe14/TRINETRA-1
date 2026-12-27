# TRINETRA Phase 6.8.2 — Candidate G Model Cards (`G1`–`G3`)

**Generated:** 2026-12-18  
**Governance Lock:** All checkpoints reside under `artifacts/world_model/candidates/candidate_g/` with `promotion_status = UNPROMOTED_RESEARCH`, `research_status = RESEARCH_ONLY / SHADOW_ONLY`, `can_auto_execute = False`, and `SAFE_MODE = True`.

---

## Model Card 1: `G1_calibrated_baseline`
- **Architecture:** Frozen compatible backbones (`E1` on CIC-17, `E2_completed`/`E3_focal` on CSE-18, `E3_wbce` on CTU-13) paired with `D1`/`D2`/`D4_63` preprocessors + `calib_anc`-fitted Temperature, Platt, Isotonic, and `FPR<=5%/10%` thresholds.
- **Artifact:** `artifacts/world_model/candidates/candidate_g/G1_calibrated_baseline/g1_calibration_bundle.pkl`
- **Key Verified Role:** Quantifies & resolves the Phase 6.6.3 `D3`-vs-`D2` preprocessing skew (`CSE-18 Unseen` ROC-AUC `0.5781 -> 0.6175`; ECE `0.3884 -> 0.2661`).

## Model Card 2: `G2_cic17` / `G2_cse18` / `G2_joint_domain_a` / `G2_ctu13`
- **Architecture (`DomainAwareTemporalG2`):** `377,041` params (`Joint A`), `331,121` (`CIC-17`), `237,301` (`CTU-13 65-D`). Domain affine adapters, 5-group semantic masked encoder, strictly causal stepwise relative deviation branch, FiLM provenance modulation, 3x causal dilated TCN (`hidden_dim=80`), decoupled forecast & current-threat heads.
- **Best Performance:** `G2_joint_domain_a` reaches `0.7860` (`CIC-17 StrictTest`), `0.6463` (`CSE-18 Known`), `0.5973` (`CSE-18 Unseen`); `G2_ctu13` reaches `0.6536` (`CTU-13 Known`, ECE `0.0690`).
- **Known Limitations:** Negative `k=1` forecasting gain vs Persistence (`-5.26%` to `-31.13%`); no pre-onset hazard head (`N/A`); `G2_ctu13` drops to `0.5089` on Murlo Scenario 8.

## Model Card 3: `G3_joint_domain_a` / `G3_cse18_transfer` / `G3_ctu13`
- **Architecture (`UncertaintyAwareMultiDomainG3`):** `388,966` params (`280-D`), `249,226` params (`65-D`). Adds monotonic cumulative hazard (`30,60,120,300s` active on CSE-18 & CTU-13, masked `N/A` on CIC-17/`live_280d`), heteroscedastic/epistemic uncertainty + MC-dropout, and train-only diagonal Mahalanobis OOD buffers.
- **Training Footprint (RTX 3050 6 GB):** Peak VRAM `47–52 MB`, `~1,400–2,400 samp/sec`, GPU inference P50 `11.1–24.1 ms`, CPU P50 `5.7–11.9 ms`.
- **Key Verified Results:** Best overall model on known/strict-dev threat detection (**`0.8094` CIC-17 Strict**, **`0.7006` CSE-18 Known** with ECE `0.0339`, **`0.7584` 30s / `0.6664` 300s** pre-onset hazard on CSE-18 Known, `-9.65%` selective error reduction on CTU-13).
- **Known Limitations:** Does **not** outperform Persistence on raw `k=1` state reconstruction; CSE-18 unseen cross-day ROC-AUC (`0.5648`) and CTU-13 Murlo (`0.5048`) remain below autonomous operational thresholds.
