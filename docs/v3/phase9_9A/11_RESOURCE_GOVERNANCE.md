# 11 — Resource Governance & Readiness Gate Status

- **Current `C:` free:** `8.63 GB` vs min `15.0 GB` → **`BLOCKED_LOW_DISK`**
- **Current `RAM` available:** `3.76 GB` vs min `4.0 GB` → **`BLOCKED_LOW_RAM`**
- **Current `D:` free:** `105.15 GB` vs rec `50.0 GB` → **PASS**
- **CUDA & PyTorch (`.venv_cuda`):** **`CUDA_GRAD_AND_RELEASE_PASS`** (`torch 2.14.0+cu126`)
- **Datasets:** **`READY`** (`3/3` materialized corpora verified, `0` non-monotonic sessions)
- **Protected Artifacts:** **`9/9 MATCHED`** | `cyberheal.db` `257` incidents (`ok`)
- **CPU Training Gate:** **`READY_CPU`** (production guard `min_ram_gb_cpu=1.2 GB` enforced)
- **GPU Training Gate:** **`BLOCKED_LOW_DISK` + `BLOCKED_LOW_RAM`** (zero gate bypass)
