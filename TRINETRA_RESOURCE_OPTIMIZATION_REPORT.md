# TRINETRA — Phase 6.1.6 Resource Optimization Report

**Date:** 2026-12-16  
**Workspace:** `D:\TRINETRA\TRINETRA-main`  
**Hardware:** `Intel Core i5-12450HX`, `16 GB` (`15.71 GiB`) RAM, `NVIDIA GeForce RTX 3050 6GB`, `D:` `59.62–59.86 GB` free

---

## 1. Root Cause Analysis: Why `C:` Storage Drops During GPU Operations

Direct WMI / Windows OS measurements (`Win32_PageFileUsage`, `Win32_PageFileSetting`, and `C:` filesystem scans) established **two exact causes**:

1. **System-Managed Pagefile on `C:` Only (`C:\pagefile.sys`):**
   - `Win32_PageFileSetting` is empty (system-managed) with only **`C:\pagefile.sys`** active (`AllocatedBaseSize = 10,061 MB`, peaking dynamically above `11,593 MB` when virtual commit spikes).
   - Because Windows assigns system virtual memory solely onto `C:` when PyTorch CUDA/cuBLAS/WDDM drivers + host Python/IDE processes exceed `15.71 GB` physical RAM, `C:` automatically loses `~1–5+ GB` during heavy GPU allocations unless physical RAM headroom is preserved (`>= 4 GB` free) or `C:` has `>= 15 GB` free headroom.
2. **Unredirected NVIDIA & ML Framework Caches on `C:`:**
   - Pre-Phase 6.1.6 inspection measured **`C:\Users\prati\AppData\Local\NVIDIA` (`1,042.83 MB`)**, **`C:\ProgramData\NVIDIA Corporation` (`1,867.60 MB`)**, `C:\Users\prati\AppData\Local\CrashDumps` (`79.12 MB`), `C:\Windows\Temp` (`13.39 MB`), and `C:\Users\prati\AppData\Local\D3DSCache` (`0.92 MB`).
   - Because `CUDA_CACHE_PATH`, `TORCH_EXTENSIONS_DIR`, `TORCHINDUCTOR_CACHE_DIR`, `TRITON_CACHE_DIR`, `JOBLIB_TEMP_FOLDER`, and `MPLCONFIGDIR` were not bound in `redirect_caches_to_d()`, JIT kernels & telemetry artifacts wrote to `C:`.

---

## 2. Implemented Redirects & Resource Safety Controls

Enhanced [resource_preflight.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/forecasting_research/resource_preflight.py):
- **Process-Local `D:` Redirection (`redirect_caches_to_d`):**
  - `TMP`, `TEMP`, `TRINETRA_TEMP_DIR`, `JOBLIB_TEMP_FOLDER` -> `D:\TRINETRA\tmp`
  - `PIP_CACHE_DIR` -> `D:\TRINETRA\pip_cache`
  - `TORCH_HOME` -> `D:\TRINETRA\torch_cache`
  - `TORCH_EXTENSIONS_DIR` -> `D:\TRINETRA\torch_extensions`
  - `TORCHINDUCTOR_CACHE_DIR` -> `D:\TRINETRA\torch_inductor`
  - `TRITON_CACHE_DIR` -> `D:\TRINETRA\triton_cache`
  - `CUDA_CACHE_PATH` -> `D:\TRINETRA\cuda_cache` (`CUDA_CACHE_MAXSIZE = 2147483648`)
  - `MPLCONFIGDIR` -> `D:\TRINETRA\mpl_cache`
  - Thread & allocator bounds: `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`, `PYTORCH_CUDA_ALLOC_CONF=max_split_size_mb:32`
- **Measured `C:` Impact After Redirect:**
  - Across **Stage B** (`CSE-18`) and **Stage C** (`CTU-13`) staged ingestion: **`0.0 MB` additional `C:` growth** (`c_free_gb` remained steady at `7.23 GB`).
  - Across GPU `bs=64 × grad_accum=4` (`eff=256`), `FP16 bs=128 × accum=2`, and `BF16 bs=256`: **`0.0 MB` `C:` consumption delta**.
  - Mandatory preflight gate preserved: full 39M runs remain guarded when `C: < 15.0 GB` or `RAM < 4.0 GB` (`7.19 GB` / `0.51 GB` at peak teardown -> `BLOCKED_FOR_FULL_39M_MATERIALIZATION`).

---

## 3. Safe Additional Storage Recovery Options (Read-Only Recommendations)

No personal files, antivirus software, or Windows settings were modified automatically:
1. Run `powercfg /h off` in an **Administrator** Command Prompt -> reclaims `~6.29 GB` (`C:\hiberfil.sys`).
2. Review/clean unused `C:\Users\prati\Miniconda3\envs` (`~4.77 GB` — TRINETRA runs cleanly on `.venv` and `D:\TRINETRA\.venv_cuda`), `C:\Users\prati\AppData\Local\NVIDIA` (`1.04 GB`), or `C:\ProgramData\McAfee\WPS` (`17.53 GB`).
3. Close Chrome / desktop browsers before heavy streaming/training to sustain `>= 4.0 GB` free RAM.
