# TRINETRA — Phase 6.1.6 Memory-Efficient & Resumable Pipeline Report

**Implementation:** [resource_preflight.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/forecasting_research/resource_preflight.py), [memmap_streaming.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/forecasting_research/memmap_streaming.py), [sequence_partitions.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/forecasting_research/sequence_partitions.py), [candidate_d_trainer.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/candidate_d_trainer.py)

---

## 1. Pipeline Enhancements Built Without Duplicating Existing Code

| Capability | Existing Base Module Reused | Phase 6.1.6 Addition |
|---|---|---|
| **Individual Staged Processing** | `load_cicids2017_session_windows`, `load_cse_cic_ids2018_causal_bins`, `load_ctu13_scenario_causal_bins` | `StagedDatasetMaterializer` processes Stage A (`CIC-17`), Stage B (`CSE-18`), and Stage C (`CTU-13`) independently per session/scenario shard onto `D:`. |
| **Adaptive Chunk Sizing** | `ResourceThresholds`, `ResourceMonitor` | Dynamically scales `50,000 -> 25,000 -> 10,000 -> 5,000` when free physical RAM drops below `4.0 / 2.0 / 1.0 GB`. |
| **Incremental Train-Only Scaler** | `ResearchFeaturePreprocessorV2` | `partial_fit` computes masked Welford mean/variance exclusively on training slices with `symlog` + constant-feature clamping + atomic JSON persistence. |
| **Lazy Memory-Mapped Sequence Loading** | `MemmapStateStore` & `CausalSequenceIndexDataset` | Stores contiguous float32 `[N, D]` base states & masks on `D:` and indexes `T=8, k=(1,3,5)` lazily (`0` dense `[N, T, D]` dumps). |
| **Atomic Checkpoint & Interruption Recovery** | `checkpoint.json` & `.pt` files | `atomic_write_json` & `atomic_save_torch_checkpoint` write same-directory `.tmp` -> `os.fsync` -> `os.replace`, persisting `checkpoint.json` even on step-0 resource-guard pause. |
| **Resource Monitoring & Auto-Pause** | `ResourceMonitor` | Tracks live `RAM`, `C:` free GB, `D:` free GB, and `c_consumption_delta_mb`; halts cleanly into `PAUSED_BY_RESOURCE_GUARD` before host OOM. |

---

## 2. Live Staged Validation (`scripts/validate_phase6_1_6_pipeline.py`)

Measured across bounded authentic slices onto `D:\TRINETRA\tmp\phase6_1_6_staged_smoke`:
- **Stage A (`CIC-IDS2017` `Monday-WorkingHours`):** `9,998` base `280-D` states committed; duplicate resume run skipped cleanly (`stage_a_resume_skipped = True`); `d_consumption_delta_mb = 51.2`.
- **Stage B (`CSE-CIC-IDS2018` `Friday-16-02`):** `224` `30s` `280-D` causal bins committed; `d_consumption_delta_mb = 81.92`; `0.0 MB` extra `C:` delta beyond Stage A.
- **Stage C (`CTU-13` `Scenario 5` Domain B `65-D`):** `61` `65-D` 30s causal bins committed in isolated `stage_c_ctu13_65d` store; `d_consumption_delta_mb = 92.16`; `0.0 MB` extra `C:` delta.
