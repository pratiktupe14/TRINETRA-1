# Phase 9.18.1 Executive Summary — Scientific Validation & Publication Pack

- Registered models reconciled: **68** (`{'PHYSICAL_NEURAL_PT': 63, 'STATISTICAL_JOBLIB': 5, 'REGISTRY_ONLY_OR_METADATA': 0}`)
- Ridge reload discrepancy resolved: `JOBLIB_ROUNDTRIP_MAX_ABS=0.0`, `float32 vs float64 max_abs=3.03e-06` (IEEE-754 rounding, NOT corruption).
- `RV01–RV60`: `{"PASS": 54, "NOT_APPLICABLE": 1, "INSUFFICIENT_EVIDENCE": 3, "BLOCKED_RESOURCE": 2}`
- Figures generated: **15** (SVG + PDF + 300-DPI PNG + CSV); `NOT_GENERATED`: **4**
- Manuscript: `manuscript_draft.md` + `manuscript_draft.tex` (`pdflatex_available=False`)
- `08_defensive_intervention`: `17959` rows (`6129` dups, `0` real ops)
- `09_recovery_outcome`: `13866` rows (`2006` dups, `0` real ops)
- Action-conditioned status: **`INSUFFICIENT_INTERVENTION_EVIDENCE`**