# Phase 9.9F.1 — Independent Scientific Audit

- **Model inventory:** **`57`** retained checkpoints (`{"PHASE_9_7_1_ANOMALY": 18, "PHASE_9_9D_PREDICTIVE": 18, "PHASE_9_9D_TCN_ABLATION": 3, "PHASE_9_9F_ACTION_WM": 18}`), `all_finite_weights = True`.
- **Fresh-process reloads (Phase 9.9F):** **`18/18`** individually verified in fresh Python subprocesses.
- **Why Phase 9.9F previously reported 6/6:** Phase 9.9F script looped over ARCH_LIST selecting seed=42 only; Phase 9.9F.1 verified ALL 18/18 individually in fresh Python subprocesses.
- **Dataset reconciliation:** `1050 + 810 = 1860`, `600 unique episode groups` (`cross_split_overlap = 0`).
- **Duration:** `404010.09 ms`.
