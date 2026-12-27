# TRINETRA — Multi-Dataset Resource-Aware Training Plan (Phase 6.0 Blueprint)

**Status:** **DESIGNED & READY WITH INFRASTRUCTURE CONDITIONS — DO NOT LAUNCH FULL TRAINING IN PHASE 6.0**  
**Safety Guarantee:** Candidates write strictly to isolated `artifacts/world_model/candidates/phase6_x/`; `best_model.pt`, `Candidate C`, thresholds, CyberHeal agents, and `cyberheal.db` remain untouched.

---

## 1. End-to-End Streaming Training Pipeline Architecture

Because raw audited datasets total **`10.50 GB` (`39,040,445` flows)** while system RAM has **`3.65 GB` currently available** (`15.71 GB` total) and **`C:\` has only `0.48 GB` free** vs **`D:\` `141.25 GB` free**, training MUST obey a disk-backed streaming design routed exclusively onto `D:\`:

```mermaid
flowchart LR
  Raw["Datasets on D:\\ (CIC-17 zip 241MB, CSE-18 6.89GB, CTU-13 2.73GB)"] --> Env["Redirect TMP/TEMP -> D:\\TRINETRA\\TRINETRA-main\\artifacts\\tmp_training"]
  Env --> Stream["Chunked Adapters (50k-100k rows) + symlog + Missing Masks"]
  Stream --> Memmap["D:\\ Disk-Backed float32 Memmap Cache (Strict Train/Val/Test Isolation)"]
  Memmap --> Loader["PyTorch Iterable/Indexed Dataset (batch=64..128, num_workers=0..2)"]
  Loader --> Train["CPU Model Training (Seeded, Huber+NLL+Focal Hazard, Early Stopping)"]
  Train --> Iso["Isolated Candidate Artifact Dir + Manifest + Checkpoint Resume"]
```

---

## 2. Resource-Safe Execution Mechanics (`Task 9`)

1. **Mandatory Temp Redirection off `C:\`:** Before importing `tempfile`/`pandas`/`numpy.memmap`, Phase 6.1 scripts must bind `TMP`, `TEMP`, and `TRINETRA_TEMP_DIR` to `D:\TRINETRA\TRINETRA-main\artifacts\tmp_training` (`141.25 GB` free), eliminating out-of-disk failures on `C:\` (`0.48 GB` free).
2. **Two-Pass Streaming Ingestion (`chunksize = 50,000–100,000`):**
   - **Pass 1 (Train Split Only):** Fit `symlog` + `StandardScaler` incrementally (`partial_fit`) strictly on chronological Training partitions without loading all sessions into RAM (`peak RAM <= 1.2 GB`).
   - **Pass 2 (Split-Isolated Serialization):** Encode `train`, `val`, and `test` partitions sequentially into chunked float32 memmap shards (with `(T - 1) + k_max` purged gaps at split boundaries).
3. **Reproducibility & Checkpointing:**
   - Fixed global seeds (`torch`, `numpy`, `random = 42, 1337, 2026` for multi-seed variance estimates).
   - Every epoch persists: `checkpoint_last.pt` (model, optimizer, LR scheduler, epoch, best metric), `checkpoint_best.pt`, `training_history.json`, and `dataset_manifest.json` (hashes, row counts, split cutoffs).
   - `EarlyStopping(patience=4, min_delta=1e-4)` monitors `val_composite_loss` (`val_huber + val_pre_onset_pr_auc`), halting automatically when validation plateaus.
4. **Domain-Separated Multi-Dataset Training Schedule:**
   - **Track 6.1A (`280-D` CICFlowMeter Track):** Train `MultiScaleGroupGatedTCN` (+ uncertainty & hazard heads) on `CIC-IDS2017` Protocol A Train + `CSE-CIC-IDS2018` Train Days (`14-02`, `15-02`, `16-02`) across multi-scale cadences (`W=20` and `30s` bins with explicit $\Delta t_{\text{bin}}$ metadata). Hold out `CIC-2017` Infiltration/Bot and `CSE-2018` `28-02 / 01-03 / 02-03` completely unseen.
   - **Track 6.1B (`65-D` Native Argus Track):** Train dedicated `MultiScaleGroupGatedTCN-NetFlow` (`input_dim = 65 + mask`) strictly inside CTU-13 (`Train [1, 2, 3, 6, 8] -> Val [4, 13] -> Test Known [5, 9, 10, 11] / Unseen [7, 12]`), preserving `world_model_280d_compatible = False`.
5. **7-Stage Predictive Integration Isolation:**
   - Phase 6.1/6.2 validates candidates strictly through `ShadowWorldModelWrapper` and offline evaluation scripts; CyberHeal `ExecutorAgent` receives **zero** experimental outputs and continues under `SAFE_MODE=True` + 18-check `GuardianSafetyEngine`.
