# TRINETRA Phase 6.6.3 — Cross-Dataset Reliability & Zero-Recall Root-Cause Report

**Data Artifact:** `TRINETRA_CROSS_DATASET_RELIABILITY_DATA.json`  
**Chart:** `artifacts/phase6_6_3_charts/03_cross_dataset_calibration_and_selective_risk.png`  
**Protocol Strictness:** Thresholds and Platt calibrators were fitted **exclusively** on separate validation splits (`val_anc.npy`), never on `test_anc.npy`, `known_test_anc.npy`, or `unseen_test_anc.npy`. No model weights were modified or retrained.

---

## 1. Root Cause of `0.0` Recall at `0.60` on Unseen CSE-CIC-IDS2018

Inspection of `E1_cic17_fusion + F3_MoE` probability distributions under `CSE-CIC-IDS2018` reveals pure **score shift / probability compression** rather than random ranking:

- On `CSE-CIC-IDS2018 unseen_test_anc` (`n=400`, `200` pos / `200` neg):
  - `ROC-AUC = 0.6662`, `PR-AUC = 0.6803` (rank ordering clearly exceeds random `0.50`).
  - However, mean positive score is only `0.2842` (mean negative `0.2529`, overall `mean_prob = 0.2686`, `max = 0.482 < 0.60`) due to CIC-17 -> CSE-18 distribution shift and `D3`/missingness uncertainty damping.
  - Because zero test samples exceed `0.60`, confusion matrix at `0.60` is `TN=200, FP=0, FN=200, TP=0` (`Recall = 0.0`, `FPR = 0.0`, `Brier = 0.2907`, `10-bin ECE = 0.231434`).

---

## 2. Labeled Evaluation Across Strictly Separated Partitions

| Dataset & Partition | Calibration / Threshold (`val_anc`-fit) | ROC-AUC | PR-AUC | Recall | Precision | FPR | Brier | 10-Bin ECE | Confusion Matrix (`TN/FP/FN/TP`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| `CIC-17 val_anc` (`n=600`) | Fixed `0.60` | `0.8265` | `0.8687` | `0.5633` | `0.9286` | `0.0433` | `0.1715` | `0.114958` | `287 / 13 / 131 / 169` |
| `CIC-17 test_anc` (`n=600`) | Fixed `0.60` | `0.7717` | `0.7946` | `0.3467` | `0.8387` | `0.0667` | `0.2173` | `0.151936` | `280 / 20 / 196 / 104` |
| `CIC-17 test_anc` (`n=600`) | `val_anc` F1 thr (`0.24`) | `0.7717` | `0.7946` | `0.7400` | `0.7138` | `0.2967` | `0.2173` | `0.151936` | `211 / 89 / 78 / 222` |
| `CIC-17 unseen_anc` (`n=600`) | Fixed `0.60` | `0.8034` | `0.8076` | `0.2000` | `0.9524` | `0.0100` | `0.2456` | `0.224364` | `297 / 3 / 240 / 60` |
| `CIC-17 unseen_anc` (`n=600`) | `val_anc` F1 thr (`0.24`) | `0.8034` | `0.8076` | `0.5900` | `0.8082` | `0.1400` | `0.2456` | `0.224364` | `258 / 42 / 123 / 177` |
| `CSE-18 val_anc` (`n=400`) | Fixed `0.60` | `0.7017` | `0.6380` | `0.0100` | `1.0000` | `0.0000` | `0.2736` | `0.239924` | `200 / 0 / 198 / 2` |
| `CSE-18 known_test_anc` (`n=400`) | Fixed `0.60` | `0.4606` | `0.4685` | `0.0000` | `0.0000` | `0.0100` | `0.3075` | `0.243012` | `198 / 2 / 200 / 0` |
| `CSE-18 known_test_anc` (`n=400`) | `val_anc` Platt (`@0.50`) | `0.4606` | `0.4685` | `0.4850` | `0.4575` | `0.5750` | `0.2803` | `0.149583` | `85 / 115 / 103 / 97` |
| `CSE-18 unseen_test_anc` (`n=400`) | Fixed `0.60` | `0.6662` | `0.6803` | `0.0000` | `0.0000` | `0.0000` | `0.2907` | `0.231434` | `200 / 0 / 200 / 0` |
| `CSE-18 unseen_test_anc` (`n=400`) | `val_anc` F1 thr (`0.24`) | `0.6662` | `0.6803` | `0.7350` | `0.5810` | `0.5300` | `0.2907` | `0.231434` | `94 / 106 / 53 / 147` |
| `CSE-18 unseen_test_anc` (`n=400`) | `val_anc` Platt (`@0.50`) | `0.6662` | `0.6803` | `0.4250` | `0.7203` | `0.1650` | `0.2317` | `0.050726` | `167 / 33 / 115 / 85` |

### Selective Prediction (OOD-Abstaining Gate) Summary
- `CIC-17 test_anc`: Coverage `86.67%` (`520/600`), selective error `0.3173`, selective recall `0.6486`, selective FPR `0.2919`.
- `CIC-17 unseen_anc`: Coverage `97.50%` (`585/600`), selective error `0.2803`, selective recall `0.5699`, selective FPR `0.1371`, selective ROC-AUC `0.7966`.
- `CSE-18 known_test_anc`: Coverage `75.00%` (`300/400`), selective error `0.5400`, selective ROC-AUC `0.4563` (severe feature/volume shift between CSE-18 known attacks and CIC-17 backbone).
- `CSE-18 unseen_test_anc`: Coverage `51.50%` (`206/400`), selective error `0.3204`, selective recall `0.4646`, selective FPR `0.1215`, **selective ROC-AUC improved from `0.6662` to `0.7199`** when OOD windows abstained.

---

## 3. Scientific Conclusion (No New Training Performed)

- Fitting Platt calibration solely on `CSE-18 val_anc` cut `CSE-18 unseen` `10-bin ECE` from `0.231434` to `0.050726`, lowered Brier from `0.2907` to `0.2317`, and restored `42.50%` recall (`72.03%` precision, `16.50%` FPR @ `0.50`) without touching test data.
- **Limitation:** `CSE-18 known_test_anc` remains poorly separated (`ROC-AUC = 0.4606`) by a CIC-IDS2017-trained backbone (`E1_cic17_fusion`) even after calibration—confirming that **domain-specific representation adaptation / fine-tuning on labeled multi-domain and consumer IPv6/Wi-Fi traffic (deferred to Phase 6.7+)** is scientifically necessary before experimental predictions could ever be considered cross-domain reliable.
