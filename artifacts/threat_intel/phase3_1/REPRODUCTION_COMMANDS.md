# TRINETRA Phase 3.1: Complete Reproduction Commands & Audit Verification

This document provides exact, deterministic commands to verify all Gate A invariants, execute the independent scientific audits, reproduce all empirical measurements, and verify negative control tests.

All commands run under PowerShell or bash with `SAFE_MODE=True` enforced.

---

## 1. Gate A: Authoritative Invariant Hash Verification

Verify that production and candidate checkpoints remain 100% bit-identical and untouched:

```powershell
# In PowerShell:
Get-FileHash -Algorithm SHA256 artifacts/world_model/best_model.pt
# Expected: 78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4

Get-FileHash -Algorithm SHA256 artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt
# Expected: 77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592

Get-FileHash -Algorithm SHA256 artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib
# Expected: 91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e
```

---

## 2. Dataset Accessibility & Integrity Verification

Verify that raw evaluation datasets are accessible and bit-identical:

```powershell
# Verify CIC-IDS2017 Archive
Get-FileHash -Algorithm SHA256 "D:\TRINETRA\file\archive.zip"
# Expected: 51c868a52e0fceebcf7252875b1a37c9a98ef7331908ca110ae0da85b3cb297d

# Verify CTU-13 Scenario 10 NetFlow
Get-FileHash -Algorithm SHA256 "D:\software download\CTU13\CTU-13-Dataset\10\capture20110818.binetflow"
# Expected: 8ae44d5059e74cf9787ffb6c2052da5574343bf7e21a71be79b76e19c3b88b2b
```

---

## 3. Independent Audit Execution Commands

Run each Phase 3.1 audit script in order:

### Step 3.1: Dataset & 280-D Feature Provenance Audit
Audits all 280 canonical state features and verifies that zero label leakage exists in the state encoder:
```powershell
python artifacts/threat_intel/phase3_1/audit_scripts/audit_dataset_and_labels.py
# Outputs:
# - artifacts/threat_intel/phase3_1/DATASET_INTEGRITY_REPORT.md
# - artifacts/threat_intel/phase3_1/FEATURE_PROVENANCE_AUDIT.csv
```

### Step 3.2: Temporal & Behavioural Leakage Investigation
Executes label permutation tests and compares Phase 3.0 synthetic shortcuts against genuine 280-D empirical telemetry:
```powershell
python artifacts/threat_intel/phase3_1/audit_scripts/audit_temporal_behaviour_leakage.py
# Outputs:
# - artifacts/threat_intel/phase3_1/TEMPORAL_BEHAVIOUR_AUDIT.md
# - artifacts/threat_intel/phase3_1/FEATURE_ABLATION_RESULTS.csv
# - artifacts/threat_intel/phase3_1/NEGATIVE_CONTROL_RESULTS.csv
```

### Step 3.3: World Model Contribution & Multi-Horizon Residual Audit
Extracts genuine multi-horizon forecasting residuals (horizons $k \in \{1, 3, 5\}$) and analyzes CTU-13 domain shift:
```powershell
python artifacts/threat_intel/phase3_1/audit_scripts/audit_world_model_contribution.py
# Outputs:
# - artifacts/threat_intel/phase3_1/WORLD_MODEL_CONTRIBUTION_AUDIT.md
```

### Step 3.4: Threat Intel, Signal Independence, Metrics Recomputation & Base Rate
Calculates mutual information, audits local IOC feeds, recomputes full confusion matrices, and performs base-rate fallacy analysis:
```powershell
python artifacts/threat_intel/phase3_1/audit_scripts/audit_threat_intel_and_metrics.py
# Outputs:
# - artifacts/threat_intel/phase3_1/SIGNAL_INDEPENDENCE_REPORT.md
# - artifacts/threat_intel/phase3_1/THREAT_INTEL_PROVENANCE_REPORT.md
# - artifacts/threat_intel/phase3_1/METRIC_RECOMPUTATION_REPORT.md
# - artifacts/threat_intel/phase3_1/BASE_RATE_ANALYSIS.csv
# - artifacts/threat_intel/phase3_1/CROSS_DATASET_GENERALIZATION_REPORT.md
# - artifacts/threat_intel/phase3_1/EVALUATION_DATA_MANIFEST.json
# - artifacts/threat_intel/phase3_1/CONFUSION_MATRICES/*.json
# - artifacts/threat_intel/phase3_1/PR_ROC_CURVES/*.json
```

---

## 4. Negative Control & Sanity Verification

To verify that the evaluation script cannot be fooled by shuffled labels:
```powershell
# Inspect the negative control results table:
Import-Csv artifacts/threat_intel/phase3_1/NEGATIVE_CONTROL_RESULTS.csv | Format-Table -AutoSize
```
Expected result: Under permuted labels, precision and F1 drop to near-zero (e.g. 0.00% on Infiltration, 10.43% on Botnet), mathematically confirming that the evaluation script's synthetic generator was strictly coupled to ground truth.

---

## 5. Base-Rate Fallacy Inspection

Inspect the positive predictive value (PPV) across realistic enterprise attack prevalences (0.1% to 5.0%):
```powershell
Import-Csv artifacts/threat_intel/phase3_1/BASE_RATE_ANALYSIS.csv | Format-Table -AutoSize
```
