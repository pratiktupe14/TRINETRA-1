# TRINETRA — Leakage-Free Evaluation & Training Protocol (Phase 6.0)

**Compliance Standard:** Extends Phase 4.1 (`Protocol A/C`) & Phase 4.3 (`FROZEN_RESEARCH_PROTOCOL.json`) causal safeguards across all multi-dataset experiments.

---

## 1. Partitioning & Isolation Rules

| Protocol Rule | Implementation Specification |
| :--- | :--- |
| **Chronological Partitioning** | Within continuous sessions (`CIC-2017` `Track 1a`): strict `70% Train / 15% Val / 15% Test` forward time ordering (`random shuffling strictly prohibited`). Inter-session datasets (`CSE-2018`, `CTU-13`) partition whole capture days/scenarios chronologically (`Train [14-16 Feb]`, `Val [20, 22 Feb]`, `Known Test [21, 23 Feb]`, `Unseen Test [28 Feb, 01-02 Mar]`). |
| **Temporal Boundary Buffer** | Mandatory gap of **`(T - 1) + k_max`** windows (e.g., `4 + 5 = 9` windows) dropped between adjacent intra-session splits so zero overlapping flow tuples appear in both Train and Val/Test. |
| **Session & Scenario Isolation** | Host rolling statistics (`NetFlowFeatureExtractor.host_history`) and window builders (`StateEncoder.reset()`) reset cleanly at every session/fold boundary. |
| **Attack-Family Unseen Holdout** | Reserve entire threat families unseen during training & validation thresholding: `Infiltration` & `Bot` in `CIC-2017` (`Proto C`) & `CSE-2018` (`28-02..02-03`), plus `Sogou` & `NSIS.ay` in `CTU-13` (`Scenarios 7, 12`). |
| **Cross-Dataset Zero-Shot Holdout** | Train on `CIC-2017` (or `CIC-2017 + 2018 Train`), freeze weights & scalers, and evaluate zero-shot on unseen target days (`2018 W=20` & `30sBins`) and separate domains (`CTU-13` via dedicated NetFlow encoder only). |
| **Train-Only Normalization & Calibration** | `symlog` / `StandardScaler` statistics, validation conformal error quantiles ($\alpha = 0.10$), temperature scaling, and alert thresholds ($\tau_{\text{val}}$) are fit **exclusively on Train / Val**. **Final Test splits remain touched ONCE at final frozen evaluation.** |

---

## 2. Anti-Leakage, Duplicate & Negative Control Gates

1. **Zero Identity Features:** `Src IP`, `Dst IP`, `Src MAC`, `Dst MAC`, `Hostname`, `Flow ID` are stripped prior to feature extraction (`host_history` uses IPs solely as causal grouping keys).
2. **Causal Feature Availability Gate:** Enforce $t_{\text{cutoff}} < t_{\text{onset}}$, `current_malicious == 0`, and $t_{\text{avail}} = t_{\text{start}} + \max(\text{flow\_duration}, 0)$ for all pre-onset samples (plus `12H` rollover repair for `CSE-2018` and causal `datetime64[ns]` sorting for `CTU-13`).
3. **Near-Duplicate & Burst Audit (`hash` Check):** Log SHA-256 hashes of canonical normalized window vectors `(T, F)` between Train and Val/Test: retain natural intra-session identical benign/SYN-flood bursts *within* a chronological split while **flagging and deduplicating any exact/near-identical synthetic template overlap across Train/Test boundaries**.
4. **Rare-Attack & Class-Imbalance Reporting:** Report PR-AUC, False Warnings per 1,000 benign observations (`FW/1k`), `FW/hr`, per-family event recall (`Bot`, `Infiltration`, `WebAttack`, `Heartbleed`, `Virut`, `Sogou`, `NSIS.ay`), and undefined flags (`None`) on single-class slices—never masking FDR under accuracy.
5. **Mandatory Negative Control Suite:** Every candidate surpassing baselines must execute `100x` Label Permutation, `100x` Score Permutation, Input Feature Shuffle, Temporal Sequence Shuffle (`[T, D]`), `DeltaT = 0` check, and Host-Context Ablation, verifying collapse to empirical chance (`ROC-AUC ~ 0.47–0.53`, $p \le 0.05$).
