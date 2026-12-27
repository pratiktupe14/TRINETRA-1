# TRINETRA Phase 3.2: Domain Shift & Schema Incompatibility Report

**Target Telemetry:** CIC-IDS2017 (CICFlowMeter) vs CTU-13 (Argus NetFlow)  
**Evaluator:** `src/shield_rca/evaluation/schema_registry.py`

---

## 1. Forensic Summary

Phase 3.1 identified that passing CTU-13 NetFlow telemetry through Candidate C's CICFlowMeter scaler caused an 87.28% FPR cascade due to:
- 120 structurally zeroed TCP flag and packet moment dimensions.
- Large negative Z-scores (z approx -3.5) from zero-padding features with non-zero training means.
- Threshold non-transferability (0.0076 vs 0.88 benign residual).

---

## 2. Phase 3.2 Remediation: Explicit Schema Rejection
In Phase 3.2, `schema_registry.py` evaluates source compatibility before inference:
```python
compat = schema_registry.evaluate_compatibility("ArgusNetFlow", "TRINETRA_Canonical_280D")
# Returns: CompatibilityStatus.INCOMPATIBLE
```
When Candidate C is invoked on CTU-13 telemetry:
- `InferenceRunner` detects `UNSUPPORTED_DOMAIN`.
- The engine **explicitly refuses inference** rather than outputting false predictions.
- **Result:** FPR is controlled at 0.00% by refusing unadapted execution, preventing operational outages.
