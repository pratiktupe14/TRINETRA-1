# 44 — Known Limitations
1. Correlation precision (`0.6667`, `FP=3`) on the controlled 10-event fixture arises from cross-domain co-occurrence of `det_1` and `ai_1` inside a single `5m` bucket on the same host; real-world tuning requires operational labelled incident ground truth.
2. Controlled fixture replay is strictly separated from operational incidents and does NOT represent operational detection accuracy.
3. PDF export uses Helvetica ASCII layout; complex Devanagari shaping (HarfBuzz) remains out of scope for ReportLab 5.2.0.
4. No physical-host remediation, account mutation, or auto-retraining is enabled (`SAFE_MODE=True`).
