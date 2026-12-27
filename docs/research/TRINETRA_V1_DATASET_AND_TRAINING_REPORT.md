# TRINETRA v1.0 — Dataset Inventory & Multi-Domain Training Report

**Total Audited Raw Corpus:** **39,040,445** network flows across **3** real cybersecurity datasets and **31** sessions/scenarios  
**Audit Source:** [TRINETRA_MULTI_DOMAIN_DATASET_AUDIT.json](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_MULTI_DOMAIN_DATASET_AUDIT.json)

---

## 1. Complete Dataset Inventory & Schema Separation

| Dataset | Raw Flows | Materialized Domain | Materialized Rows | Cadence | Wall-Clock Timestamps & Hazard Supervision | Class Balance (Train -> Eval) |
|---|---:|---|---:|---|---|---|
| **CIC-IDS2017** (`D:\TRINETRA\file\archive.zip`) | `2,830,743` | **Domain A (`280-D`)** | `283,052` | `10`-flow sliding windows (window `20`) | `False` (`N/A` pre-onset hazard; flow index only) | Train `29.48%` -> Strict `test_dev` `26.89%` |
| **CSE-CIC-IDS2018** (`D:\sih 2026\CyberHeal\data\cic_ids2018\processed`) | `16,233,002` | **Domain A (`280-D`)** | `10,569` | `30s` uniform time bins (`10` day-sessions) | `True` (`30s, 60s, 120s, 300s` hazard active) | Train `20.92%` -> Known `16.57%` / Unseen **`38.91%`** (`2.93x` shift) |
| **CTU-13** (`D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset`) | `19,976,700` | **Domain B (`65-D`)** | `15,802` | `30s` uniform NetFlow bins (`13` scenarios) | `True` (`30s, 60s, 120s, 300s` hazard active) | Train `21.03%` -> Known `39.81%` / Unseen `67.07%` / Murlo `55.23%` |
| **Total Corpus** | **`39,040,445`** | `Domain A (280-D)` + `Domain B (65-D)` | **`309,423`** | Dataset-specific | Strictly separated (`merged_with_280d = False`) | `0` non-finite values across all tensors |

*Safety Invariant:* Zero binary executables inside dataset archives are ever executed; dataset paths resolve portably via `src/shield_rca/config_paths.py` (`TRINETRA_CICIDS2017_ZIP`, `TRINETRA_CICIDS2018_DIR`, `TRINETRA_CTU13_DIR`).

---

## 2. Leakage-Free Partitioning & Preprocessing Discipline

1. **Zero Train/Val/Calib/Strict-Test Overlap:**
   - Verified `0` exact anchor overlaps across `train`, `val_es`, `calib`, and `test_dev` on CIC-IDS2017 (`198,036` / `21,130` / `21,029` / `42,369`). Legacy `unseen_anc_dev_legacy` (Phase 6.3 artifact overlapping `33,546` anchors with train) was formally deprecated and replaced by zero-overlap `StrictTest_Dev` in Phase 6.8.2.
   - CSE-CIC-IDS2018 enforces day-isolated splits (`train` `2,835`, `val_es` `1,432`, `calib` `1,085`, `known_test_dev` `1,810`, `unseen_test_dev` `3,287`).
   - CTU-13 enforces scenario-isolated splits (`train` `7,464`, `val_es` `3,933`, `calib` `491`, `known_test_dev` `1,241`, `unseen_test_dev` `167`, Scenario 8 Murlo `2,325`).
2. **Train-Only Scaling & Masking (`inference_preprocessor.py`):**
   - `symlog` transform (`sign(x) * log1p(|x|)`) followed by `train`-fitted `StandardScaler`, `280-D` missingness masks (CIC-17 missingness `1.07%`), constant-feature masking, and domain affine adapters (`DomainSepA` / `DomainB`).
   - `ShadowIntelligenceService` loads model-specific contracts (`preprocessor_v2.json` / `state_scaler.joblib`) at inference and never refits scalers at runtime.

---

## 3. Hardware & Training Summary (RTX 3050 6 GB Laptop GPU)

- **Isolated Training Environment:** `D:\TRINETRA\.venv_cuda` (`torch+cu` on NVIDIA GeForce RTX 3050 Laptop GPU 6 GB, Intel Core i5-12450HX, 16 GB RAM), completely separate from the application runtime `D:\TRINETRA\TRINETRA-main\.venv`.
- **Candidate D (`D1`–`D4`) & Candidate G (`G1`–`G3`) Execution Footprint:** Peak VRAM `47–52 MB` (`~1,400–2,400 samples/sec`), trained on `2.16 GB` disk-backed memmaps on `D:` drive with atomic checkpointing, early stopping, and protected SHA-256 preservation.
- **No Unapproved Retraining in v1.0:** All checkpoints from Candidate C through Candidate G remain frozen and unpromoted (`0/25` experimental models promoted).
