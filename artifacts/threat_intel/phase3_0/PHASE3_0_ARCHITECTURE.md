# TRINETRA Phase 3.0: Multi-Signal Threat Intelligence Architecture

## 1. System Overview
TRINETRA Phase 3.0 transitions network threat detection from fragile standalone residual thresholding to an authoritative **Multi-Signal Evidence Correlation Architecture**.

The core operational pipeline:
```
NETWORK TELEMETRY
       │
       ▼
NETWORK STATE BUILDER (280-D Canonical State)
       │
       ▼
WORLD MODEL FORECAST (TemporalContextResidualModel, k in {1, 3, 5})
       │
       ├────────────────────────────────┐
       ▼                                ▼
[Signal A: Predictive Anomaly]   [Signal D: Network Behaviour]
       │                                │
       ├────────────────────────────────┤
       ▼                                ▼
[Signal B: Sentinel Rules]       [Signal C: Temporal Progression]
       │                                │
       ├────────────────────────────────┤
       ▼                                ▼
[Signal E: Threat Intel IOCs]    [Signal F: Asset Context & Maint]
       │                                │
       └────────────────┬───────────────┘
                        ▼
       MULTI-SIGNAL CORRELATION ENGINE
                        │
                        ▼
             EVIDENCE AGGREGATION &
           BASE-RATE FALLACY RESOLUTION
                        │
         ┌──────────────┴──────────────┐
         ▼                             ▼
   [OBSERVATION]             [HIGH_CONFIDENCE_THREAT]
(Single signal spike;         (3+ Corroborating Signals;
 no alert raised)              Requests Human SOC Review)
                                       │
                                       ▼
                             CYBERHEAL ORCHESTRATION
                             (SAFE_MODE=True Enforced)
```

## 2. Six Independent Security Signals
1. **Signal A (World Model Predictive Anomaly):** Evaluates multi-horizon residuals $\|y_{pred} - y_{actual}\|$, group contributions, and trajectory deviation. Explicitly treated as an uncalibrated anomaly indicator, not an attack probability.
2. **Signal B (Sentinel Detection):** Known signature and rule-based detector hits with provenance and confidence.
3. **Signal C (Temporal Progression):** Multi-window persistence, score trend acceleration, and regime shift tracking.
4. **Signal D (Network Behaviour):** Empirical network-behavioral metrics: SYN/ACK ratio, flow burst rate, and fan-out probe count.
5. **Signal E (Threat Intelligence):** Local/offline indicator matches (IP, CIDR, domain, hash) with TTL check and confidence.
6. **Signal F (Endpoint & Asset Context):** Criticality rating, role, allowlists, and active maintenance window suppression.

## 3. Base-Rate Fallacy Resolution
In Phase 2.9, standalone World Model thresholding suffered from severe false alarm rates on real network traffic (e.g. 69 FPs to 2 TPs on Infiltration, Precision 2.8%).
Phase 3.0 solves this by enforcing:
- Single anomalous signals with zero corroboration are held in `OBSERVATION`.
- Threat alerts are only generated when independent evidence converges (`SUSPICIOUS` or `HIGH_CONFIDENCE_THREAT`).
- Active maintenance windows explicitly contradict threat hypotheses (`contradicts_threat=True`), completely eliminating false alarms during planned administrative activities.
