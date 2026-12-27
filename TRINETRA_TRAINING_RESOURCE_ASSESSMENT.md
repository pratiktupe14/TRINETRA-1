# TRINETRA — Training Infrastructure & Resource Assessment (Phase 6.0)

**Host Audited:** Windows 11 (`10.0.26200-SP0`), Python `3.12.10` (`.venv`), PyTorch `2.14.0+cpu`  
**Audit Method:** Direct `psutil`, `torch.cuda`, `shutil.disk_usage`, and filesystem inspection (zero training executed).

---

## 1. Verified Hardware & Storage Measurements

| Resource | Measured Value | Phase 6.1 Engineering Implication |
| :--- | :--- | :--- |
| **CPU** | Intel64 (`Family 6 Model 151 Stepping 2`), **`8` physical cores / `12` logical threads** | Supports efficient CPU multi-threaded `torch.set_num_threads(8)` training for compact `< 500K`-parameter models (`1–4 ms` inference). |
| **System RAM** | **`15.71 GB` Total (`3.65 GB` currently available; `76.8%` in use)** | Cannot load `10.50 GB` of raw datasets in RAM; requires strict chunked streaming (`50k–100k` rows) + OS page-backed float32 memmaps (`<= 1.2 GB` working RAM). |
| **GPU & CUDA** | **None (`CUDA_AVAILABLE = False`, `CUDA_VERSION = None`, `torch 2.14.0+cpu`)** | Prohibits large sequence transformers or high-VRAM batch sizes; models must stay `150K–450K` params with `batch_size = 64–128`. |
| **Disk `D:\` (Workspace)** | `312.50 GB` total / **`141.25 GB` free** | Ample headroom for memmap shards, candidate checkpoints, and experiment manifests under `D:\TRINETRA\TRINETRA-main\`. |
| **Disk `C:\` (OS System)** | `162.22 GB` total / **`0.48 GB` (`~490 MB`) free — CRITICAL** | **High risk of `ENOSPC` failure** if Windows `tempfile` writes memmaps or CSV intermediates into `C:\Users\...\AppData\Local\Temp`! Must override `TMP`/`TEMP` onto `D:\`. |

---

## 2. Verified On-Disk Dataset Availability

- **`CIC-IDS2017`:** `D:\TRINETRA\file\archive.zip` — **`240,838,240` bytes** (`sha256: 51c868a526d3ad493ca0cdd6630d9cb608b6818c19a5bb883c017bf3ad48b666`), `8` CSVs streamed cleanly in-memory without unzipping to `C:\`.
- **`CSE-CIC-IDS2018`:** `D:\sih 2026\CyberHeal\data\cic_ids2018\processed` — **`10` files, `6,886,649,507` bytes**. Note `Thuesday-20-02-2018` (`4.05 GB`, `7.95M` rows) MUST be read via chunked Pandas iterators (`chunksize=100_000`) with dtype downcasting to `float32`.
- **`CTU-13` NetFlow:** `D:\TRINETRA\isolated_ctu13_binetflow` (`13` scenarios, **`2,728,325,603` bytes**) and `D:\sih 2026\CyberHeal\data\ctu13` (`13` scenarios, `2,728,325,603` bytes).

---

## 3. Resource-Safe Candidate Training Specifications

1. **Pre-Flight Temp Directory Redirect Guard:** Every Phase 6.1 training entry point enforces `artifacts/tmp_training/` on `D:\` (`141.25 GB` free) via `tempfile.tempdir` & `TMP`/`TEMP` env overrides and aborts if `shutil.disk_usage("D:\\").free < 10 GB` or if `C:\` is accidentally targeted.
2. **Estimated CPU Budgets (Based on Measured Candidate C `208.56s` for `6` Epochs / `493K` Pairs):**
   - `MultiScaleGroupGatedTCN` (`~310K` params, `T=8..16`): est. `~45–90s` per epoch on `CIC-2017 + CSE-2018 W=20 + 30s` (`~15–25 min` for `15` max epochs with early stopping patience `4`).
   - `CTU-13 65-D` Native Track (`15,802` causal `30s` bins): `< 2 min` end-to-end on CPU.
3. **Mandatory Reliability & Experiment Controls:** `num_workers = 0` (avoids Windows multiprocessing RAM duplication under `3.65 GB` free RAM), reproducible seeds (`42, 1337, 2026`), `checkpoint_last.pt` epoch resume, `early_stopping(patience=4)`, isolated `artifacts/world_model/candidates/phase6_x/` directories validated via `CandidateArtifactManager`, and SHA-256 dataset/config manifests.
