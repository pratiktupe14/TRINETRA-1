# TRINETRA — Phase 6.1.2 Temporal Sequence & Partitioning Report

**Implementation:** [sequence_partitions.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/forecasting_research/sequence_partitions.py)  
**Partition Manifest:** [TRINETRA_DATASET_PARTITION_MANIFEST.json](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_DATASET_PARTITION_MANIFEST.json)  
**Leakage Audit:** [TRINETRA_DATA_LEAKAGE_AUDIT.json](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_DATA_LEAKAGE_AUDIT.json)

---

## 1. Zero-Duplication Causal Sequence Generation

- **Context Length:** `T = 8` steps (`SequenceSpec.context_len = 8`).
- **Forecast Horizons:** `k ∈ {1, 3, 5}` (`k_max = 5`).
- **Memory Layout:** Base states `[N, D]` and masks `[N, D]` reside in disk-backed float32 `np.memmap` shards on `D:`. `CausalSequenceIndexDataset` extracts `[a - 7 : a + 1]` and targets `[a + 1, a + 3, a + 5]` lazily by anchor index `a`, avoiding **`17.53 GB`+** of dense overlapping `[N, 8, 280]` copies (`5.91 GB` vs naive `17.53 GB`+ window tensor dumps).
- **Multi-Scale Cadence Support:** Both flow-order windows (`CIC-IDS2017 W=20, S=10`, `dt_bin_sec=0.0`, `time_unit="window_step"`) and wall-clock 30s bins (`CSE-CIC-IDS2018` / `CTU-13`, `dt_bin_sec=30.0`, `time_unit="seconds"`) carry explicit cadence/time-unit metadata rather than fabricating calendar timestamps for timestamp-less CIC-2017 flows.
- **Strict Pre-Onset Hazard Masking:** `hazard_valid = 1.0` ONLY when `time_unit == "seconds"` and `build_pre_onset_targets` marks an eligible clean pre-onset step (`~active` & non-censored `t_last - t >= 300s`). Timestamp-less CIC-2017 sequences enforce `hazard_valid = 0.0` (`6,986 / 6,986` train anchors masked out of hazard loss vs `202 / 212` eligible anchors on CSE-18 `Friday-16-02-2018`).

---

## 2. Leakage-Free Multi-Protocol Partitions (Protocols A–E)

| Protocol | Scope & Strategy | Boundary Buffer / Holdout | Verified Status |
|---|---|---|---|
| **Protocol A (Within-Dataset Forecasting)** | Intra-session chronological `70% Train / 15% Val / 15% Test` (Domain A CIC-2017 via `CicIds2017PartitionManager`) | `buffer_size = (8 - 1) + 5 = 12` steps dropped at split boundaries | `0` index collisions (`6,986` train / `1,487` val / `1,489` test anchors) |
| **Protocol B (Multi-Class Classification)** | Stratified/chronological holdout with focal/class weights protecting rare attacks (`< 100` obs: `Heartbleed`, `Web Sql Injection`, `Infiltration`) | Train-only scaler & imputer fit | Config frozen in manifest |
| **Protocol C (Unseen Attack Family)** | Entire attack families held out from training/thresholding (`CIC-2017`: `Infiltration`, `Bot`; `CSE-2018`: `28-02`, `01-03`, `02-03`; `CTU-13`: `Scenario 7 Sogou`, `Scenario 12 NSIS.ay`) | Zero unseen family exposure in Train/Val | Manifest verified |
| **Protocol D (Cross-Dataset Generalization)** | `CIC-2017 -> CSE-2018` zero-shot & `CIC-2017 + CSE-2018 Train -> 21-02/23-02/28-02/01-03/02-03`; `CTU-13` strictly confined to Domain B | Separate `280-D` vs `65-D/31-D` encoders | Enforced in code & manifest |
| **Protocol E (Pre-Onset Forecasting, H=300s)** | Timestamped wall-clock series only (`CSE-2018` 12H-repaired + `CTU-13` Argus); timestamp-less `CIC-2017` explicitly excluded from `y_hazard` loss | Causal `t_avail = t_start + max(Dur, 0)` sorting + right-censoring trim | Verified (`202` eligible CSE-18 smoke anchors) |

---

## 3. Anti-Leakage Audit Results (`TRINETRA_DATA_LEAKAGE_AUDIT.json`)

- **Train vs Val (`6,986` vs `1,487`):** `index_boundary_collisions = 0` (`boundary_isolated = True`), `cross_split_exact_hash_collisions = 0` (`0.0` rate across `5,000` hashed train windows).
- **Train vs Test (`6,986` vs `1,489`):** `index_boundary_collisions = 0` (`boundary_isolated = True`), `cross_split_exact_hash_collisions = 0` (`0.0` rate).
- **Interrupted Checkpoint Recovery:** Reloading `MemmapStateStore` cleanly skipped previously committed `CIC17_Monday-WorkingHours` without incrementing `row_cursor`.

