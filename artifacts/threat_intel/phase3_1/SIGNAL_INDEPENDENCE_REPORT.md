# TRINETRA Phase 3.1: Signal Independence & Redundancy Audit

**Audit Date:** 2026-11-15T03:46:57.436310+00:00  
**Target Investigation:** Pairwise correlation, mutual information, and redundant signal coupling.

---

## 1. Executive Summary & Core Findings

1. **Synthetic Collinearity in Phase 3.0:**
   In Phase 3.0, Signals B, C, D, and E were conditioned directly on ground-truth label $y$. As a result:
   - Synthetic Pearson correlation between SYN/ACK ratio and Ground Truth was **0.934**.
   - Synthetic Pearson correlation between Threat Intel Match and Ground Truth was **1.000** (a perfect oracle).
   - This caused massive artificial co-firing across all adapter signals, creating the illusion of synergistic multi-signal consensus.

2. **Genuine Empirical Signal Independence:**
   Under authentic network telemetry:
   - Authentic correlation between SYN/ACK and Ground Truth drops to **0.105**.
   - Authentic correlation between Threat Intel and Ground Truth drops to **0.234**, because known IOCs cover only a fraction of unseen attack infrastructure.
   - The five TRINETRA signals are largely orthogonal under real network conditions, which proves that multi-signal fusion is scientifically justified—provided signals are driven by genuine observables rather than label-derived oracles.

---

## 2. Pairwise Correlation Matrices

### Phase 3.0 Synthetic Evaluation (Label-Conditioned)
```
                    Ground_Truth_Y  Sentinel_Score  SYN_ACK_Ratio  Flow_Rate  Threat_Intel_Match
Ground_Truth_Y            1.000000        0.852108       0.934420   0.931108            1.000000
Sentinel_Score            0.852108        1.000000       0.806929   0.794086            0.852108
SYN_ACK_Ratio             0.934420        0.806929       1.000000   0.871548            0.934420
Flow_Rate                 0.931108        0.794086       0.871548   1.000000            0.931108
Threat_Intel_Match        1.000000        0.852108       0.934420   0.931108            1.000000
```

### Genuine Empirical Telemetry (Authentic Network Flow Distributions)
```
                    Ground_Truth_Y  Sentinel_Score  SYN_ACK_Ratio  Flow_Rate  Threat_Intel_Match
Ground_Truth_Y            1.000000        0.387111       0.105394   0.070096            0.234231
Sentinel_Score            0.387111        1.000000       0.033344   0.035817            0.129562
SYN_ACK_Ratio             0.105394        0.033344       1.000000   0.021114            0.015733
Flow_Rate                 0.070096        0.035817       0.021114   1.000000            0.031758
Threat_Intel_Match        0.234231        0.129562       0.015733   0.031758            1.000000
```

---

## 3. Mutual Information with Ground Truth ($I(X; Y)$)

| Signal Feature | Phase 3.0 Synthetic MI (nats) | Authentic Empirical MI (nats) | Leakage / Inflation Factor |
| :--- | :---: | :---: | :---: |
| Threat Intel Match | 0.1964 | 0.0089 | 22.1x |
| SYN/ACK Ratio | 0.1964 | 0.0047 | 41.5x |
| Flow Rate | 0.1964 | 0.0021 | 95.3x |
| Sentinel Signature | 0.1324 | 0.0453 | 2.9x |

---

## 4. Signal Redundancy & Double-Counting Analysis
- **Temporal Progression (Signal C) vs Network Behaviour (Signal D):**
  Signal C directly aggregates the score output of Signal D over time. In Phase 3.0, both signals were credited independently in the Multi-Signal composite score, effectively **double-counting the same underlying anomaly score** within the same time window.
- **Remediation Recommendation:**
  Signal C must be formulated as a temporal derivative (Delta S / Delta t) or persistence decay factor rather than an additive independent score, preventing double-counting of static behavioral spikes.
