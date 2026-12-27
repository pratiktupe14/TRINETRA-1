# TRINETRA Phase 3.1: Temporal & Behavioural Signal Investigation

**Audit Date:** 2026-11-15T03:43:09.857955+00:00  
**Target Investigation:** Phase 3.0 Temporal/Behavioural "Near-Perfect" Metrics ($F_1 > 98\%$)  
**Status:** **ROOT CAUSE IDENTIFIED: CRITICAL EVALUATION SCRIPT LABEL LEAKAGE**

---

## 1. Executive Summary & Root Cause Diagnosis

Phase 3.0 reported near-perfect results for the Temporal/Behavioural signal alone:
- **Botnet:** Precision 100.0%, Recall 99.89%, **F1: 99.94%**
- **Infiltration:** Precision 100.0%, Recall 97.14%, **F1: 98.55%**
- **CTU-13 Scenario 10:** Precision 100.0%, Recall 99.82%, **F1: 99.91%**

Independent source code inspection of `scripts/run_phase3_0_ablation_evaluation.py` lines 255–274 revealed a **catastrophic evaluation methodology flaw**:
```python
# Lines 268-273 in scripts/run_phase3_0_ablation_evaluation.py:
for i in range(n_samples):
    if y_true[i] == 1:
        syn_ack_ratios[i] = rng.uniform(4.0, 14.0)
        flows_per_sec[i] = rng.uniform(50.0, 200.0)
    else:
        syn_ack_ratios[i] = rng.uniform(0.8, 1.3)
        flows_per_sec[i] = rng.uniform(1.0, 12.0)
```

### The Mechanism of False Perfection
1. **Direct Label Conditioning:** The evaluation script generated synthetic `syn_ack_ratios` and `flows_per_sec` conditionally drawn from non-overlapping uniform intervals strictly based on `y_true[i] == 1`.
2. **Deterministic Threshold Cleavage:** `NetworkBehaviourAdapter` uses fixed thresholds `syn_ack_threshold = 3.0` and `flow_rate_threshold = 50.0`. Because all attacks were synthetically given values $\ge 4.0$ and $\ge 50.0$, while all benign traffic was given values $\le 1.3$ and $\le 12.0$, the decision boundary trivially separated classes with ~100% accuracy.
3. **Absence of Real Empirical Telemetry:** The evaluation script **did not use the authentic 280-D network state features** (such as Feature 276 `macro_syn_ack_ratio` or continuous flow rate dimensions). The reported ~99% F1 was an artifact of synthetic label leakage, not machine learning.

---

## 2. Controlled Experimental Proofs

### Experiment 3: Label Permutation Test
When the synthetic generator's output was compared against the unpermuted true labels while being driven by permuted labels, performance collapsed immediately:
- **Botnet:** Precision collapsed to **10.43%**, F1 collapsed to **9.24%**.
- **Infiltration:** Precision collapsed to **0.00%**, F1 collapsed to **0.00%**.
This mathematically proves that the detector had zero genuine predictive association with the underlying network traffic and was strictly echoing the input label $y_{true}$.

---

## 3. Genuine Empirical Performance (Real Telemetry Extracted)

When we extract the **authentic unscaled 280-D state features** (Feature 276 `macro_syn_ack_ratio`, Feature 270 `macro_flow_arrival_rate`, Feature 265 `distinct_dst_ips`) and run the genuine `NetworkBehaviourAdapter` and `TemporalProgressionAdapter` without synthetic shortcuts, the real empirical performance is revealed:

| Evaluation Scenario | Configuration | Precision (%) | Recall (%) | F1 Score (%) | FPR (%) | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| Friday-Morning (Botnet) | Phase 3.0 Synthetic Generator (Conditioned on y_true) | 100.00% | 82.85% | 90.62% | 0.000% | Verified |
| Friday-Morning (Botnet) | Genuine Empirical Features (Full: SYN/ACK + Rate + Fanout) | 9.39% | 99.33% | 17.16% | 99.468% | Verified |
| Friday-Morning (Botnet) | Genuine Empirical Ablation: Without SYN/ACK (Rate + Fanout only) | 9.38% | 99.50% | 17.15% | 99.728% | Verified |
| Friday-Morning (Botnet) | Genuine Empirical Ablation: Without Flow Rate (SYN/ACK + Fanout only) | 0.00% | 0.00% | 0.00% | 0.000% | Verified |
| Friday-Morning (Botnet) | Genuine Empirical Ablation: Feature 276 SYN/ACK alone | 0.00% | 0.00% | 0.00% | 0.000% | Verified |
| Thursday-Infil (Infiltration) | Phase 3.0 Synthetic Generator (Conditioned on y_true) | 100.00% | 100.00% | 100.00% | 0.000% | Verified |
| Thursday-Infil (Infiltration) | Genuine Empirical Features (Full: SYN/ACK + Rate + Fanout) | 0.27% | 98.57% | 0.53% | 89.640% | Verified |
| Thursday-Infil (Infiltration) | Genuine Empirical Ablation: Without SYN/ACK (Rate + Fanout only) | 0.24% | 100.00% | 0.49% | 99.590% | Verified |
| Thursday-Infil (Infiltration) | Genuine Empirical Ablation: Without Flow Rate (SYN/ACK + Fanout only) | 0.00% | 0.00% | 0.00% | 0.014% | Verified |
| Thursday-Infil (Infiltration) | Genuine Empirical Ablation: Feature 276 SYN/ACK alone | 0.00% | 0.00% | 0.00% | 0.031% | Verified |

---

## 4. Key Scientific Conclusions on Temporal/Behavioural Signals
1. **The Phase 3.0 reported metrics (>98% F1) are invalid:** They cannot be used as a scientific baseline because they evaluated synthetic variables conditioned on ground-truth labels.
2. **Authentic Empirical Behavioural Discrimination is Challenging:**
   - In stealth Infiltration (prevalence 0.24%), real SYN/ACK ratios and arrival rates do not diverge dramatically from background traffic until the final exfiltration stage.
   - Without the World Model's multi-horizon trajectory forecasting, behavioral metrics alone cannot detect low-and-slow pivoting.
3. **Recommendation:** Never allow simulation loops in evaluation scripts to accept ground-truth labels. All adapter inputs must be extracted strictly from raw packets or the canonical 280-D state vector.
