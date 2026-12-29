# 26 — Explainability, PSI Drift & OOD Missingness

- **Explainability:** `explain_reconstruction_error` reports top-5 residual features with **`causality_claimed=False`** and explicit benign alternatives.
- **PSI Drift (`Monday -> Wednesday`):** Computed across 8 sampled state columns (`8` stored in `ai_drift_reports`).
- **OOD 20% Missing-Feature Stress (`M5_DENSE_AE s=42`):** Clean mean `0.841099` → Masked mean `1.168623` (`ratio=1.3894`, `finite_all=True`).
