# Phase 9.9C vs 9.9D Baseline Alignment Reconciliation

- **Observed discrepancy:** Persistence MAE on `CIC17_Wednesday-workingHours` differed slightly between Phase 9.9C and Phase 9.9D (`K=1: 0.705059 vs 0.705293`, `K=10: 1.029452 vs 1.027034`).
- **Root cause:** Phase 9.9C evaluated each horizon independently over `[0 .. len - K]`, whereas Phase 9.9D aligned **all** baselines and neural architectures to the exact shared window intersection `CTX=8, max(H)=10` -> `[7 .. len - 11]` (`2,983` shared target steps on Wednesday).
- **Resolution:** Phase 9.9E preserves the strict shared `[7 .. len - 11]` target alignment for all ensemble, early-warning, conformal, and bootstrap comparisons so no model gets an unfair horizon-boundary advantage.
