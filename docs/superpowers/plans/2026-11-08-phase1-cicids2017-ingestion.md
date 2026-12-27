# Implementation Plan — TRINETRA Phase 1: CIC-IDS2017 Real Data Ingestion & Preprocessing

**Date:** 2026-11-08  
**Scope:** `d:\TRINETRA\TRINETRA-main`  
**Dataset:** `d:\TRINETRA\file\archive.zip`  
**Production Checkpoint SHA-256 Baseline:** `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4`  
**Test Baseline:** 345 passed, 3 skipped, 104 warnings (100% green)

---

## 1. Overview & Architectural Goals
Phase 1 implements a memory-safe, streaming, deterministic ingestion and preprocessing pipeline for the 2.83-million-flow CIC-IDS2017 dataset (`archive.zip`). This establishes the foundational pipeline for future candidate training without modifying production weights, training any models, or corrupting state encodings.

---

## 2. File Decomposition & Boundaries

### 2.1 New Modules to Implement:
1. `src/shield_rca/evaluation/cicids2017_adapter.py`:
   - Core `CicIds2017Adapter` subclassing `DatasetAdapter`.
   - Direct ZIP stream reader with chunked streaming (`zipfile.ZipFile` + `pd.read_csv`).
   - Strict 78-feature mapping engine with mutually exclusive categories (67 Alias, 6 Derived, 5 Unavailable).
   - Safe division logic for zero-duration flows and variance derivation from standard deviations.
   - Explicit protocol provenance engine (`observed`, `inferred_tcp`, `inferred_udp`, `unknown`).
   - Source port missingness tracking.
   - Data quality auditing (NaNs, Infs, negative durations, out-of-range ports, duplicate flow checks).
   - Session boundary manager ensuring strict file isolation.
2. `src/shield_rca/evaluation/cicids2017_partitions.py`:
   - Reproducible partitioning metadata generator for:
     - Protocol A: Temporal state forecasting (causal chronological intra-session split).
     - Protocol B: Multiclass attack detection (stratified group split with rare class handling).
     - Protocol C: Unseen zero-day attack generalization (`UnseenAttackEvaluator` splits).
   - Deterministic seed management.
3. `src/shield_rca/evaluation/cicids2017_service.py`:
   - High-level clean ingestion service interface (`CicIds2017IngestionService`) for orchestrating pipeline runs, generating artifact outputs in `artifacts/datasets/cic_ids2017/`, and preparing data for downstream candidate training.
4. `tests/test_cicids2017_adapter.py`:
   - Comprehensive test suite testing ZIP streaming, header validation, feature mapping, derived calculations, protocol provenance, session isolation, label normalization, data quality tracking, memory safety, and checkpoint preservation.

### 2.2 Integration Touchpoints (Preserving Backward Compatibility):
1. `src/shield_rca/evaluation/__init__.py`:
   - Export `CicIds2017Adapter` alongside existing `CicIds2018Adapter` and `Ctu13Adapter`.
2. `src/shield_rca/evaluation/dataset_adapters.py`:
   - Add alias / factory helper if needed, without modifying existing `CicIds2018Adapter` logic.

### 2.3 Output Artifact Directory:
- `artifacts/datasets/cic_ids2017/`:
  - `manifest.json`
  - `feature_mapping_report.json`
  - `data_quality_report.json`
  - `label_distribution.json`
  - `session_metadata.json`
  - `partition_metadata.json`
  - `preprocessing_config.json`
  - `reproducibility.json`
  - `processing.log`

---

## 3. Step-by-Step Task Breakdown

### Task 1: Protocol Provenance & Derived Feature Mapping Engine
- Implement exact 78-feature transformation functions:
  - 67 canonical aliases verified against CIC-IDS-2017 column variations.
  - 6 derived formulas with safe zero division protection:
    - `fwd_pkt_len_var`, `bwd_pkt_len_var`, `flow_pkt_len_var`, `flow_iat_total`, `fwd_bytes_per_s`, `bwd_bytes_per_s`.
  - 5 unavailable columns with explicit defaults:
    - `src_port` (0.0, marked missing)
    - `protocol` (derived with provenance flags: observed, inferred_tcp, inferred_udp, unknown)
    - `fwd_pkt_len_skew`, `bwd_pkt_len_skew`, `flow_pkt_len_skew` (0.0).
- Unit tests verifying exact 78 output columns and correct mathematical values.

### Task 2: Implement Streaming `CicIds2017Adapter`
- Support streaming from `D:\TRINETRA\file\archive.zip` without extracting to disk.
- Chunked processing with memory monitoring (`gc.collect()` between chunks).
- Session tracking across all 8 CSV files.
- Separate storage/tracking of `raw_label`, `binary_label`, and `attack_category`.
- Data quality audits: detection and counting of missing, infinite, negative duration, duplicate rows.

### Task 3: Implement Partition Metadata Generator
- Protocol A (Temporal forecasting): intra-session causal 70/15/15 split.
- Protocol B (Multiclass classification): stratified split preserving rare attacks (`Heartbleed`, `SQL Injection`, `Infiltration`).
- Protocol C (Unseen generalization): hold out `Infiltration` (Thursday PM) and `Bot` (Friday AM).

### Task 4: Ingestion Service & Artifact Generation
- Create `CicIds2017IngestionService` to run full or sampled ingestion passes.
- Generate isolated artifact files in `artifacts/datasets/cic_ids2017/`.
- Validate 280-dimensional `NetworkStateEncoder` compatibility with the generated flow features.

### Task 5: Comprehensive Test Suite & Regression Verification
- Run `tests/test_cicids2017_adapter.py`.
- Run full pytest test suite (ensuring 0 regressions across existing 345 tests).
- Re-verify SHA-256 hash of production model `artifacts/world_model/best_model.pt`.

### Task 6: Final Documentation & Verification Report
- Author `TRINETRA_PHASE1_IMPLEMENTATION_REPORT.md` (root and artifact dir).
- Present complete verification findings and await Phase 2 authorization.

