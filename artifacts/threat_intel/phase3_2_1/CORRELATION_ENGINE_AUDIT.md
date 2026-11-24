# TRINETRA Phase 3.2.1: Multi-Signal Correlation Engine Investigation

**Project:** TRINETRA — Predictive Autonomous Cyber Defence System  
**SIH Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Audit Phase:** 3.2.1 (Correlation Engine Investigation)  
**Safety Status:** `SAFE_MODE=True` (Strictly Enforced; Read-Only)  
**Date:** 2026-11-24  

---

## 1. Executive Summary

This forensic investigation traced the exact decision logic of TRINETRA's `MultiSignalCorrelationEngine` (`src/shield_rca/threat_intel/engine.py`) and its integration with `CleanInferenceRunner` (`src/shield_rca/evaluation/inference_runner.py`).

The objective was to uncover why Config 8 ("Full Research Correlation") predicted `alert = 1` for **100% of all samples** (an always-positive collapse), while Config 9 ("Full Correlation without World Model") predicted `alert = 0` for **100% of all samples** (an always-negative collapse).

### Root Cause Summary:
The collapse of Config 8 was caused by two critical implementation defects in `inference_runner.py`:
1. **Raw Feature Mean Passed as Forecasting Residual:** The unnormalized mean of raw network counters (`np.mean(features[i])` $\approx 50$ to $50,000$) was passed into `WorldModelSignalAdapter`, which expects a normalized residual ($0.0 \le \text{residual} \le 1.0$). This forced Signal A into `SeverityLevel.HIGH` and `is_anomalous = True` on **100% of all flows**.
2. **Entity IP Collision in Temporal Persistence:** Every sample across thousands of network flows was attributed to the identical dummy IP `"192.168.10.50"`. This caused `TemporalProgressionAdapter` to accumulate perpetual anomaly persistence, forcing Signal C into `is_anomalous = True` on **100% of all subsequent flows**.
3. **Two-Signal Corroboration Trigger:** With Signal A and Signal C both permanently anomalous, the engine satisfied `num_corroborating >= 2` on every single window, automatically categorizing all traffic as `AssessmentCategory.SUSPICIOUS` and setting `alerts[i] = 1`.

---

## 2. Step-by-Step Execution Trace of Config 8

The execution pipeline for each sample $i$ under Config 8 proceeds as follows:

```mermaid
flowchart TD
    A["Raw State features[i]<br/>(Durations, Packets, Bytes > 100)"] --> B["Inference Runner:<br/>aggregate_residual = np.mean(features[i])"]
    B --> C["WorldModelSignalAdapter.evaluate()<br/>aggregate_residual (e.g. 524.3) >= thresh_high (0.50)"]
    C --> D["Signal A: score = 1.0, is_anom = True, conf = 0.85<br/>(100% of samples)"]
    
    E["Hardcoded target_ip = '192.168.10.50'<br/>(Shared by all 3,822 samples)"] --> F["TemporalProgressionAdapter.record_and_evaluate()<br/>Continuous anomaly history accumulates on '192.168.10.50'"]
    D --> F
    F --> G["Signal C: score = 1.0, is_anom = True, conf = 0.80<br/>(100% of samples after window 3)"]
    
    D --> H["Corroboration Engine: num_corroborating = [SigA, SigC] = 2"]
    G --> H
    H --> I["_assess_signals: num_corroborating >= min_suspicious (2)"]
    I --> J["Category: AssessmentCategory.SUSPICIOUS"]
    J --> K["Alert Decision: alerts[i] = 1<br/>(100.0% ALWAYS-POSITIVE COLLAPSE)"]
```

### Forensic Code Inspection:
1. **The Magnitude Mismatch:**
   In `src/shield_rca/evaluation/inference_runner.py` (line 276):
   ```python
   assessment = engine.correlate_event(
       target_ip="192.168.10.50",
       aggregate_residual=float(np.mean(features[i])),
       sentinel_detected=sent_hit,
       ...
   )
   ```
   In `src/shield_rca/threat_intel/signals.py` (lines 142–148):
   ```python
   if aggregate_residual >= self.thresh_high:  # thresh_high = 0.50
       severity = SeverityLevel.HIGH
       is_anom = True
   ```
   Because `features[i]` contains raw features like `Flow Duration` ($10^6$), `Flow Bytes/s` ($10^5$), and `Total Packets` ($10^3$), its arithmetic mean is orders of magnitude greater than $0.50$. Thus, Signal A was triggered on 100% of benign flows.

2. **The Dummy IP Entity Collision:**
   In `src/shield_rca/threat_intel/signals.py` (lines 207–218):
   ```python
   def record_and_evaluate(self, entity_key, current_score, is_anomalous, timestamp):
       history = self._history[entity_key]
       history.append((timestamp, current_score, is_anomalous))
       # Calculates persistence as consecutive anomalous windows
   ```
   Because `entity_key` was hardcoded to `"192.168.10.50"` across all samples, history never reset. After 3 windows, persistence reached maximum, locking Signal C into permanent anomaly.

3. **The Alert Threshold Binding:**
   In `src/shield_rca/threat_intel/engine.py` (lines 405–407):
   ```python
   elif num_corroborating >= self.min_suspicious:  # min_suspicious = 2
       category = AssessmentCategory.SUSPICIOUS
   ```
   In `src/shield_rca/evaluation/inference_runner.py` (line 283):
   ```python
   alerts[i] = 1 if assessment.category in (AssessmentCategory.SUSPICIOUS, AssessmentCategory.HIGH_CONFIDENCE_THREAT) else 0
   ```
   Every sample evaluated to `SUSPICIOUS`, forcing `alerts[i] = 1`.

---

## 3. Dissection of Config 9 (Always-Negative Collapse)

In Config 9 ("Full Research Correlation w/o World Model"), line 299 sets:
```python
aggregate_residual = 0.0  # Zeroed World Model
```
- Signal A evaluated to `score = 0.0`, `is_anomalous = False`.
- Instant anomaly was `False`. Signal C persistence remained at 0 (`is_anomalous = False`).
- Sentinel hit probability was only 0.005 (`sentinel_fpr = 0.005`).
- Total corroborating signals were 0 for over 99.5% of samples, and at most 1 when Sentinel fired.
- For 0 or 1 corroborating signal, the engine assigned `AssessmentCategory.OBSERVATION` or `NORMAL`.
- Because an alert requires `SUSPICIOUS` or `HIGH_CONFIDENCE_THREAT`, Config 9 produced **zero alerts for 100% of samples**.

---

## 4. Scientific Conclusion

The reported performance of Config 8 and Config 9 in Phase 3.2 did not reflect machine-learned threat correlation or multi-signal intelligence. Config 8 was an accidental always-positive detector ($FPR = 100\%$), while Config 9 was an accidental always-negative detector ($TPR = 0\%$).
