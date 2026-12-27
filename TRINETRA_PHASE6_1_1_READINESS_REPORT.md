# TRINETRA — Phase 6.1.1 CUDA Training Environment & CTU-13 Readiness Report

**Date:** 2026-12-09  
**Workspace:** `D:\TRINETRA\TRINETRA-main`  
**Final Verdict:** **`READY WITH CONDITIONS`** *(GPU training capable on `NVIDIA GeForce RTX 3050 6GB Laptop GPU` via `D:\TRINETRA\.venv_cuda`, subject to keeping all caches/temp on `D:` and freeing desktop RAM before full streaming training.)*

---

## 1. Executive Summary

- **Isolated CUDA Environment Ready:** Created `D:\TRINETRA\.venv_cuda` (`Python 3.12.10`, `torch 2.14.0+cu126`, CUDA `12.6`, cuDNN `91002`, `pip check` exited `0`) while leaving `D:\TRINETRA\TRINETRA-main\.venv` (`torch 2.14.0+cpu`) untouched.
- **GPU Compute & Mixed Precision Verified:** Forward/backward/optimizer, tensor matmul, FP16 AMP + `GradScaler`, BF16 AMP, checkpoint `save/load`, and CPU fallback parity (`max_diff = 8.9854e-05`) all passed in [TRINETRA_GPU_COMPATIBILITY_REPORT.json](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_GPU_COMPATIBILITY_REPORT.json).
- **Optimal Device & Batch Configuration Measured:** Across all `16` benchmarked configurations in [TRINETRA_CPU_GPU_BENCHMARK.csv](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_CPU_GPU_BENCHMARK.csv) (`BenchTCNModel`, `187,416` params), **`cuda:0` + `FP32` + `batch_size=256`** achieved **`32,425.94 samples/sec`** (`7.895 ms/step`, `33.91 MiB` allocated / `52.0 MiB` reserved VRAM, `0.893 ms` single-sample P50 inference, `~15.22 s` estimated per `493k` CIC-17 epoch) — **`3.0x` faster** than the fastest CPU config (`cpu FP32 bs=256` at `10,815.59 samples/sec`).
- **CTU-13 Configured & Validated:** `start_trinetra.ps1` now auto-discovers `TRINETRA_CTU13_DIR=D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset` (`13` `.binetflow` files totaling `19,976,700` flow rows / `2,728,325,603` bytes + `13` `.pcap` files totaling `77,009,987,473` bytes). `NativeNetFlowPipeline` (`31-D`, `world_model_280d_compatible=False`) and `load_ctu13_scenario_causal_bins` (`65-D`) passed cleanly without touching the `280-D` World Model.
- **Full Regression & Preservation Verified:** `START_TRINETRA.bat -CheckOnly` passed (`EXIT_CODE=0`), full isolated `pytest` passed **`510 passed, 0 failed, 0 skipped`** in `53.65 s` against the live CTU-13 path, and all `5/5` protected SHA-256 hashes (database + 4 frozen checkpoints/scalers) remain bit-identical.

---

## 2. Synchronized CPU vs GPU Benchmark Summary

Measured in isolated processes (`.venv` for CPU, `.venv_cuda` for GPU) with `torch.cuda.synchronize()` around timed steps (`30` steps per config):

| Device | Precision | Batch Size | Throughput (samples/s) | Avg Step (ms) | Fwd / Bwd (ms) | Infer P50 (ms) | Est. 493k Epoch (s) | Peak VRAM Alloc / Res (MiB) | Peak RAM RSS (MiB) | Temp (°C) | Finite |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `cpu` | `FP32` | `32` | `1,299.31` | `24.628` | `3.998 / 20.439` | `1.574` | `379.85` | `0.0 / 0.0` | `289.80` | `N/A` | `True` |
| `cpu` | `FP32` | `64` | `4,170.56` | `15.346` | `4.540 / 10.648` | `1.248` | `118.34` | `0.0 / 0.0` | `295.57` | `N/A` | `True` |
| `cpu` | `FP32` | `128` | `4,565.68` | `28.035` | `5.978 / 21.912` | `0.958` | `108.10` | `0.0 / 0.0` | `301.88` | `N/A` | `True` |
| `cpu` | `FP32` | `256` | `10,815.59` | `23.670` | `7.732 / 15.798` | `0.573` | `45.63` | `0.0 / 0.0` | `321.85` | `N/A` | `True` |
| `cuda:0` | `FP32` | `32` | `6,308.63` | `5.072` | `1.810 / 3.013` | `1.124` | `78.23` | `20.51 / 26.0` | `1,554.52` | `55` | `True` |
| `cuda:0` | `FP32` | `64` | `12,384.22` | `5.168` | `1.724 / 3.209` | `2.773` | `39.85` | `22.22 / 28.0` | `1,583.99` | `56` | `True` |
| `cuda:0` | `FP32` | `128` | `8,534.17` | `14.999` | `4.396 / 9.935` | `2.078` | `57.83` | `26.04 / 28.0` | `1,583.84` | `56` | `True` |
| **`cuda:0`** | **`FP32`** | **`256`** | **`32,425.94`** | **`7.895`** | **`2.413 / 5.016`** | **`0.893`** | **`15.22`** | **`33.91 / 52.0`** | **`1,575.34`** | **`56`** | **`True`** |
| `cuda:0` | `FP16` | `128` | `13,327.84` | `9.604` | `3.203 / 6.059` | `1.538` | `37.03` | `24.40 / 28.0` | `1,593.07` | `55` | `True` |
| `cuda:0` | `FP16` | `256` | `26,823.74` | `9.544` | `2.734 / 6.552` | `3.089` | `18.40` | `31.04 / 52.0` | `1,594.47` | `55` | `True` |
| `cuda:0` | `BF16` | `128` | `13,507.11` | `9.476` | `3.152 / 5.904` | `4.286` | `36.54` | `24.40 / 30.0` | `1,610.44` | `54` | `True` |
| `cuda:0` | `BF16` | `256` | `16,190.74` | `15.812` | `5.500 / 9.678` | `2.067` | `30.48` | `31.04 / 52.0` | `1,612.18` | `54` | `True` |

**Engineering Observation:** For narrow `<=500K`-param temporal models (`BenchTCNModel`, `187,416` params), **`FP32` at `batch_size=256`** (`32,425.94 samples/s`) outperforms `FP16` (`26,823.74/s`) and `BF16` (`16,190.74/s`) because AMP autocast kernel wrapper overhead exceeds Tensor Core gains on narrow `128`-channel layers, while utilizing only `0.55%` (`33.91 / 6,144 MiB`) of VRAM. Both `FP16` and `BF16` remain verified finite for wider (`>1M`-param) candidate models in [TRINETRA_OPTIMAL_TRAINING_CONFIG.yaml](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_OPTIMAL_TRAINING_CONFIG.yaml).

---

## 3. CTU-13 & Multi-Dataset Configuration Findings

Configured [start_trinetra.ps1](file:///D:/TRINETRA/TRINETRA-main/start_trinetra.ps1#L212-L222) so unset `TRINETRA_CTU13_DIR` resolves automatically to `D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset` (`TRINETRA_PHASE6_1_DATASET_MANIFEST.json`):

| Scenario | `.binetflow` File | Size (Bytes) | Flow Rows |
|---|---|---:|---:|
| `scenario_1` | `1/capture20110810.binetflow` | `386,629,271` | `2,824,636` |
| `scenario_2` | `2/capture20110811.binetflow` | `247,231,783` | `1,808,122` |
| `scenario_3` | `3/capture20110812.binetflow` | `639,643,247` | `4,710,638` |
| `scenario_4` | `4/capture20110815.binetflow` | `153,789,874` | `1,121,076` |
| `scenario_5` | `5/capture20110815-2.binetflow` | `17,766,203` | `129,832` |
| `scenario_6` | `6/capture20110816.binetflow` | `76,780,048` | `558,919` |
| `scenario_7` | `7/capture20110816-2.binetflow` | `15,630,512` | `114,077` |
| `scenario_8` | `8/capture20110816-3.binetflow` | `403,955,463` | `2,954,230` |
| `scenario_9` | `9/capture20110817.binetflow` | `285,841,002` | `2,087,508` |
| `scenario_10` | `10/capture20110818.binetflow` | `179,074,339` | `1,309,791` |
| `scenario_11` | `11/capture20110818-2.binetflow` | `14,596,615` | `107,251` |
| `scenario_12` | `12/capture20110819.binetflow` | `44,718,958` | `325,471` |
| `scenario_13` | `13/capture20110815-3.binetflow` | `262,668,288` | `1,925,149` |
| **Total (`13` scenarios)** | **`13` `.binetflow` + `13` `.pcap` (`77,009,987,473` B)** | **`2,728,325,603`** | **`19,976,700`** |

- **Non-traffic File Note:** Scenario `7` contains `sogou_explorer_silent_1.4.0.418_2136.exe` (CTU-13 malware distribution artifact); untouched and excluded by `.binetflow` discovery.
- **Schema Isolation Verified:**
  - `NativeNetFlowPipeline.analyze_offline_source` on Scenario 5 (`2,000` rows): `status=COMPLETED_OFFLINE`, `extracted_feature_dim=31`, `world_model_280d_compatible=False`, `hosts_flagged=3`.
  - `load_ctu13_scenario_causal_bins` on Scenario 5 (`20,000` rows, `bin_seconds=30.0`): `raw_states.shape=(61, 65)`, repaired `non_monotonic_raw_count=7,068` via `StartTime + Dur`.
- **Sibling Datasets Verified:** `D:\TRINETRA\file\archive.zip` (`240,838,240` bytes), `D:\sih 2026\CyberHeal\data\cic_ids2018\processed` (`10` files, `6,886,649,507` bytes), and `D:\TRINETRA\file\CTU13.zip` (`2,534,977,146` bytes).

---

## 4. Preservation, Launcher & Regression Validation

1. **`START_TRINETRA.bat -CheckOnly`:** Exited `0` — `[OK] Datasets checked: synthetic_pcap=True cicids2017_zip=True cicids2018_dir=True ctu13_dir=True ctu13_zip=True`, `[OK] Database verified: DB_OK version=2 incidents=257 tables=12 chain_valid=True`.
2. **Full Isolated `pytest` (`TRINETRA_CTU13_DIR=D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset`):** **`510 passed, 0 failed, 0 skipped, 42 warnings in 53.65s`**.
3. **Protected Artifact SHA-256 Integrity (Verified Post-Pytest):**
   - `artifacts/incidents/cyberheal.db`: `487804D4D0B0FBD9CEB9B436137E838E5816B8F36458C660DF6DE7630114924E`
   - `artifacts/world_model/best_model.pt`: `78ED7A009373E6460F7416FD645E2060513AC165F6CFAD66244D4A519C2565A4`
   - `artifacts/world_model/state_scaler.joblib`: `05C489B7C02EC778657299F566E755C31A002B208FAB299EC8A1579F14D83952`
   - `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt`: `77ECAC277112416EFBD44C810540644AB81E00E556DE1B57EFF5BC0897296592`
   - `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib`: `91C97144E87E14522BCC74B832440A504A74D73DD96DD465703D35BA03BD361E`
4. **`SAFE_MODE=True` & Candidate C `UNPROMOTED`** strictly preserved.

---

## 5. Conditions Before Starting Full Training (`READY WITH CONDITIONS`)

1. **System Drive Space Critically Low (`C:` = `0.06 GB` free):** Never install packages or write `TMP`/`TEMP`/`TORCH_HOME`/checkpoints to `C:`. Always export `TMP`, `TEMP`, `PIP_CACHE_DIR`, `TORCH_HOME`, and `TRINETRA_TEMP_DIR` to `D:\TRINETRA\...` (`60.02 GB` free).
2. **Host RAM Contention (`15.71 GB` total; `~1.55–1.61 GB` RSS for CUDA PyTorch):** Close unnecessary desktop applications so at least `4 GB` physical RAM is free before launching multi-dataset streaming training, and keep `num_workers=0` with chunked streaming / `D:` memmap caching.
3. **No Full Model Training Started:** Environment setup and benchmark validation only; Phase 6.1 full candidate training awaits explicit authorization.
