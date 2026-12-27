# TRINETRA Phase 3.2: Redesigned Temporal Signal (Signal C) Specification

**Module:** `src/shield_rca/threat_intel/temporal_engine.py`  
**Class:** `RedesignedTemporalEngine`

---

## 1. Mathematical Foundation

Signal C is formulated to evaluate physical temporal rates of change and multi-window persistence:

1. **Discrete Difference:**
   Delta S_t = S_t - S_{t-1}
2. **Instantaneous Rate of Change:**
   R_t = (S_t - S_{t-1}) / Delta t
3. **Exponentially Weighted Moving Average (EWMA):**
   EWMA_t = alpha * S_t + (1 - alpha) * EWMA_{t-1}
4. **Rolling Robust Spread (MAD):**
   MAD(S) = median(|S - median(S)|)
5. **Robust Z-Score with Relative Scale Floor:**
   Z_t^{robust} = |S_t - median(S)| / max(1.4826 * MAD(S), max(0.05 * |median|, 0.10))

---

## 2. Elimination of Signal Coupling & Double Counting
In Phase 3.0, Signal C simply repeated Signal D's instantaneous score. In Phase 3.2:
- Signal D evaluates **instantaneous network state** (SYN/ACK ratio, flow rate magnitude).
- Signal C evaluates **temporal acceleration and persistence duration** over time.
- A single isolated network burst produces a high Signal D score but LOW Signal C persistence score, preventing false positive containment.
