# TRINETRA — Phase 6.1 Hardware & GPU Readiness Report

**Audit Date:** 2026-12-09  
**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System (SIH26153)  
**Hardware Readiness Verdict:** **`READY WITH CONDITIONS`**  
*(An NVIDIA GeForce RTX 3050 6GB Laptop GPU and compatible NVIDIA driver `581.86` / CUDA `13.0` are physically present, while `.venv` currently runs `torch 2.14.0+cpu`, `C:` has only `4.47 GB` free, and desktop available RAM was measured at `0.35–0.43 GB` free under active background load.)*

---

## 1. Detected System & PyTorch Hardware Specifications

| Subsystem | Directly Measured Specification | Source |
| :--- | :--- | :--- |
| **OS** | `Windows-11-10.0.26200-SP0` | `platform.platform()` |
| **CPU Model** | `12th Gen Intel(R) Core(TM) i5-12450HX` | `Win32_Processor` |
| **CPU Topology & Clock** | **`8` Physical Cores / `12` Logical Processors** (`MaxClockSpeed = 2400 MHz`) | `Win32_Processor` |
| **System RAM** | **`15.71 GB` Total** (`0.43 GB` free / `97.3%` used at PyTorch check; `0.35 GB` free before benchmark) | `psutil.virtual_memory()` |
| **Discrete GPU** | **`NVIDIA GeForce RTX 3050 6GB Laptop GPU`** (`6,144 MiB` dedicated VRAM, WDDM, `0 / 6144 MiB` used, `54°C`, `69W` cap) | `nvidia-smi` / `Win32_VideoController` |
| **Integrated GPU** | `Intel(R) UHD Graphics` (`DriverVersion 32.0.101.7026`) | `Win32_VideoController` |
| **NVIDIA Driver & Max CUDA** | Driver **`581.86`** (`WMI: 32.0.15.8186`), **`CUDA Version: 13.0`** | `nvidia-smi` |
| **Existing `.venv` Python** | `3.12.10` at `D:\TRINETRA\TRINETRA-main\.venv\Scripts\python.exe` (Base: `C:\Users\prati\AppData\Local\Programs\Python\Python312\python.exe`) | `sys.executable` / `Get-Command` |
| **Existing `.venv` PyTorch** | **`2.14.0+cpu`** (`TORCH_CUDA_COMPILED = None`, `TORCH_CUDA_AVAILABLE = False`, `MKL_ENABLED = True`, `TORCH_NUM_THREADS = 8`) | `torch` runtime |
| **`C:` Drive (`Windows-SSD`)** | `162.22 GB` total / **`4.47 GB` (`4,578.8 MB`) free — CRITICALLY LOW** | `Win32_LogicalDisk` |
| **`D:` Drive (`New Volume`)** | `312.50 GB` total / **`66.99 GB` (`68,599.2 MB`) free** | `Win32_LogicalDisk` |

---

## 2. GPU & CUDA Compatibility Analysis

1. **Physical GPU Acceleration Supported:** The laptop's `NVIDIA GeForce RTX 3050 6GB Laptop GPU` (Ampere architecture, `6,144 MiB` dedicated GDDR6 VRAM) with NVIDIA Driver **`581.86`** supports up to **CUDA `13.0`** driver API (`CUDA 12.x / 13.x` forward-compatible PyTorch wheels run natively without updating drivers).
2. **Why `.venv` Currently Reports `CUDA_AVAILABLE = False`:** `D:\TRINETRA\TRINETRA-main\.venv` has the **CPU-only PyTorch (`2.14.0+cpu`)** build installed (`TORCH_CUDA_COMPILED = None`).
3. **Environment Separation Strategy (Preserves Working `.venv`):**
   - **Keep `D:\TRINETRA\TRINETRA-main\.venv` untouched** for the FastAPI backend, CyberHeal orchestration, and the `510`-test CI suite.
   - **When authorized for GPU training**, create an **isolated training environment solely on `D:`** (e.g., `D:\TRINETRA\.venv_cuda`) using base Python `3.12.10` and a CUDA-enabled PyTorch wheel compatible with Driver `581.86` (e.g., official PyTorch CUDA 12.6 or 12.8 wheel index: `--index-url https://download.pytorch.org/whl/cu126` or `cu128`), routing **`PIP_CACHE_DIR`**, **`TMP`**, **`TEMP`**, **`TORCH_HOME`**, and **`HF_HOME`** to `D:\TRINETRA\...` so **zero bytes** are written onto `C:`.
   - **CPU Fallback Configuration:** If GPU environment setup is skipped or unavailable, the existing `.venv` supports deterministic CPU training using `MKL`/`oneDNN` (`torch.set_num_threads(8)`), slower per epoch (~2–4+ min/epoch compute for 493K pairs) cleanly within `~300 MB` RSS overhead.

---

## 3. Recommended Training Device, Batch Sizes & Configuration

| Setting | Recommended GPU Mode (`D:\TRINETRA\.venv_cuda` — Primary) | Memory-Safe CPU Mode (`.venv` — Fallback) |
| :--- | :--- | :--- |
| **Target Device** | `cuda:0` (`NVIDIA GeForce RTX 3050 6GB Laptop GPU`) | `cpu` (`12th Gen Intel Core i5-12450HX`, `8` MKL threads) |
| **Precision** | Mixed Precision AMP (`torch.amp.autocast('cuda', dtype=torch.bfloat16)` or `float16` + `GradScaler`) | `float32` (`MKL_ENABLED=True`) |
| **Sequence Models (`~150K–450K` params)** | `[B, T=8..16, D=280]` `MultiScaleGroupGatedTCN` / `GRU` / `TCN` | Same compact models (`<= 450K` params) |
| **Batch Size** | **`batch_size = 256`** (`512` feasible for `< 450K`-param T=8 sequences within `6 GB` VRAM; peak VRAM est. `< 1.0 GB` leaving `> 5 GB` margin for Windows WDDM) | **`batch_size = 128`** (`3,938.3` samples/sec measured vs `1,912.5` at `bs=64`) |
| **DataLoader Workers** | **`num_workers = 0`**, `pin_memory = True` (prevents Windows multiprocessing host RAM cloning under low free RAM) | **`num_workers = 0`**, `pin_memory = False` |
| **Optimizer & Regularization** | `AdamW(lr=1e-3, weight_decay=1e-4)`, cosine/plateau LR, `grad_clip_norm=1.0`, `EarlyStopping(patience=4)` | Same |
| **Ingestion Mode** | Two-pass chunked streaming (`50k–100k` rows) -> `float32` memmap shards strictly on `D:` | Same (`<= 1.2 GB` working RAM delta) |

---

## 4. Storage & Memory Safety Plan

1. **Protect `C:` (`4.47 GB` Free):**
   - `2.5–3.5 GB` CUDA PyTorch wheels + pip cache + large Pandas/NumPy `tempfile` memmaps (`> 124 MiB` each) can quickly exhaust `C:`'s remaining `4.47 GB`!
   - **Mandatory pre-flight env bindings for any Phase 6.1 training:**
     ```powershell
     $env:TMP = "D:\TRINETRA\TRINETRA-main\artifacts\tmp_training"
     $env:TEMP = "D:\TRINETRA\TRINETRA-main\artifacts\tmp_training"
     $env:PIP_CACHE_DIR = "D:\TRINETRA\pip_cache"
     $env:TORCH_HOME = "D:\TRINETRA\torch_cache"
     ```
2. **Protect System RAM (`15.71 GB` Total, Currently `0.35–0.43 GB` Free):**
   - At inspection time, desktop applications and IDE processes held `~15.3 GB` (`97.3%`). Before running any multi-dataset streaming/training job, close heavy browser/desktop sessions so **`>= 4–6 GB` RAM** is free.
   - Because all memmap tensors use `num_workers = 0` and streaming chunk size `50,000–100,000` rows, active Python RSS remains compact (`195.2 MB -> 296.4 MB` measured in benchmark; `< 1.2 GB` target during full CSV chunking).
3. **Estimated Disk & VRAM Budget on `D:` (`66.99 GB` Free):**
   - Optional isolated `D:\TRINETRA\.venv_cuda` + pip cache: **`~4.5–6.0 GB`** (purge `pip_cache` after install to reclaim `~2.5 GB`).
   - Streamed `float32` memmap shards (`CIC-2017` + `CSE-2018` train/val/test sequences + `CTU-13 65-D`): **`~3.0–6.0 GB`** transient on `D:`.
   - Candidate checkpoints (`~1–5 MB` each), manifests, and logs: **`< 0.2 GB`**.
   - **Peak Dedicated VRAM (`6,144 MiB` available):** `< 512–1,024 MiB` for `187K–450K`-param temporal batches (`bs=256`), safe under WDDM display overhead.

---

## 5. Measured Benchmark & Estimated Training Duration

A lightweight **CPU** read-only throughput benchmark was executed in `.venv` (`torch 2.14.0+cpu`, `8` MKL threads) on an `187,416`-parameter dilated causal 1D-TCN network (`[batch, T=8, D=280]`, Huber loss, backward pass, `AdamW` step):

| Configuration Tested (Live Measure) | Params | Step Time (`ms`) | Throughput (`samples/s`) | Measured RSS Delta | Est. Compute Time (`493,539` CIC-17 Pairs / Epoch) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| CPU (`i5-12450HX`), `batch_size = 64` | `187,416` | `33.46 ms` | `1,912.5` | `+101.2 MB` (`195.2 -> 296.4 MB`) | **`258.1 s`** (`~4.3 min` / epoch, compute only) |
| CPU (`i5-12450HX`), `batch_size = 128` | `187,416` | **`32.50 ms`** | **`3,938.3`** | `~101 MB` | **`125.3 s`** (`~2.1 min` / epoch, compute only) |

**Projected Phase 6.1 Training Duration Estimates:**
- **CPU Fallback (`.venv`, `bs=128`, `~310K` params `MultiScaleGroupGatedTCN`):** `~2.5–4.5 min/epoch` on CIC-2017 (`493K` pairs) or `~8–12 min/epoch` on combined multi-dataset windows (`15` max epochs -> `~1.5–3 hours` wall-clock with disk I/O + validation, earlier if stopped at `patience=4`).
- **CUDA GPU Mode (`D:\TRINETRA\.venv_cuda`, `RTX 3050 6GB`, `bs=256`, AMP):** Not directly benchmarked because CUDA PyTorch is not installed yet; expected multi-fold speedup on convolutions/linear layers relative to `125.3 s/epoch` CPU compute, making `6–15` epochs complete rapidly while disk memmap streaming becomes the dominant overhead.

---

## 6. Hardware Readiness Verdict & Protected Assets Verification

- **Verdict:** **`READY WITH CONDITIONS`**
  1. Do not use `C:` (`4.47 GB` free) for temp caches, pip caches, or virtual environments—pin all caches and isolated GPU training env onto `D:` (`66.99 GB` free).
  2. Free desktop RAM prior to training launch (`0.35–0.43 GB` currently available of `15.71 GB`) and keep `num_workers = 0` + streaming ingestion.
  3. Preserve existing `.venv` unchanged; authorize an isolated `D:\TRINETRA\.venv_cuda` environment if GPU-accelerated training is desired before starting Phase 6.1.
- **Preservation Check:** All `5` protected SHA-256 hashes (`cyberheal.db` `487804d4...`, `best_model.pt`, prod `state_scaler.joblib`, Candidate C `candidate_model.pt`, Candidate C `state_scaler.joblib`) confirmed **`5/5` unchanged**; zero drivers installed, zero dependencies replaced, zero training started.
