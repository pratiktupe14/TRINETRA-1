# TRINETRA Phase 3.2: Adaptive Benign-Baseline Calibration Specification

**Module:** `src/shield_rca/calibration/adaptive_baseline.py`  
**Class:** `AdaptiveBaselineCalibrator`

---

## 1. Architectural Design

The adaptive baseline continuously estimates normal local network behaviour and detects statistically significant deviations without label supervision:

1. **Cold-Start Warmup (`INSUFFICIENT_BASELINE`):**
   - Requires a minimum of 50 valid observations before entering trusted operation.
2. **Robust Multi-Feature Anomaly Scoring:**
   - Evaluates median and MAD across all 280 canonical dimensions.
3. **Contamination Protection:**
   - Suspicious samples (Z_robust >= 3.5) are strictly excluded from history buffer updates.
4. **Freeze & Rollback:**
   - Freezes upon sustained drift. Maintains full versioned history for rollback.
