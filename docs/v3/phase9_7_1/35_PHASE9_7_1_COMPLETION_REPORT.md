# 35 — Phase 9.7.1 Completion Report

- **Branch:** `develop-v3` | Starting commit: `1ee840af074289352f9d9f017fcc63dc0df9e92f`
- **Overall Acceptance Classification:** **`B. CORE TRAINING COMPLETE WITH DOCUMENTED OPTIONAL MODEL LIMITATIONS`** *(real multi-seed PyTorch training completed on CPU for ALL 6 architectures `M5`–`M10` × 3 seeds = `18` verified checkpoints, `6/6` fresh-process reload `max_abs_diff=0.0`, genuine classical/baseline/ensemble evaluation with real positives/negatives; full RTX 3050 GPU training honestly remains `BLOCKED_RESOURCE` due to `C: < 15 GB` and `RAM < 4 GB`, though isolated CUDA gradient smoke check passed).*
- **Strongest Candidates:** `CIC17_280D` ROC-AUC → `M11_Ensemble_Classical` (`0.8195`); F1 → `M3_OneClassSVM` (`0.2857`); Neural ROC-AUC → `M5_DENSE_AE` (`0.7952 ± 0.0065`); Cross-dataset `CSE18` → `M5_DENSE_AE` (`0.6148 ± 0.0073`); `CTU13_65D` → `M2_LOF_Novelty` (`0.8702`).
- **Experiments A–Z:** `25 PASS`, `1 BLOCKED_RESOURCE` (`A` — full GPU training gate), `0 FAIL`.
- **Verification:** Focused `15 passed`; full pytest `717 passed, 42 warnings in 173.30s (0 fail, 0 skip)`; Vite `1,827` modules (`8.72s`); Launcher `exit 0`; Playwright `30/30` (`ports_released=True`); Protected artifacts `9/9`.
- **Phase 9.8:** NOT started.
