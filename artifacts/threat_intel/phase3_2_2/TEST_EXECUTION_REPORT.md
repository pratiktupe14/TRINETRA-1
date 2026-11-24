# TRINETRA Phase 3.2.2: Benchmark Execution & Remediation Report

**Execution Date:** 2026-11-24T04:57:47.808838+00:00
**Total Elapsed Time:** 89.80 seconds
**Safety Mode:** SAFE_MODE=True
**Gate A Status:** PASSED (Checkpoints 100% Bit-Identical Pre and Post Execution)

## 1. Primary Benchmark Results Summary (CIC-IDS2017)

| Session | Configuration | Precision | Recall | F1 | FPR | ROC_AUC | PR_AUC | Domain_Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Friday-Morning (Botnet) | Config 1: World Model Only | 2.22% [0.4-11.6] | 0.25% [0.0-1.4] | 0.45% | 1.287% [0.96-1.72] | 0.4874 | 0.0943 | SUPPORTED_IN_DISTRIBUTION |
| Friday-Morning (Botnet) | Config 2: Sentinel Only | 15.38% [7.2-29.7] | 1.49% [0.7-3.2] | 2.71% | 0.965% [0.69-1.35] | 0.4908 | 0.1064 | SUPPORTED_IN_DISTRIBUTION |
| Friday-Morning (Botnet) | Config 3: Temporal Signal Only | 4.35% [0.8-21.0] | 0.25% [0.0-1.4] | 0.47% | 0.643% [0.43-0.97] | 0.4559 | 0.0932 | SUPPORTED_IN_DISTRIBUTION |
| Friday-Morning (Botnet) | Config 4: Adaptive Baseline Only | 0.00% [0.0-10.7] | 0.00% [0.0-0.9] | 0.00% | 0.936% [0.66-1.32] | 0.5002 | 0.0991 | SUPPORTED_IN_DISTRIBUTION |
| Friday-Morning (Botnet) | Config 5: Behaviour Plus Temporal | 9.38% [3.2-24.2] | 0.74% [0.2-2.2] | 1.38% | 0.848% [0.59-1.22] | 0.5167 | 0.1099 | SUPPORTED_IN_DISTRIBUTION |
| Friday-Morning (Botnet) | Config 6: Behaviour Plus Adaptive Baseline | 13.02% [9.2-18.2] | 6.95% [4.9-9.9] | 9.06% | 5.469% [4.76-6.28] | 0.5701 | 0.1202 | SUPPORTED_IN_DISTRIBUTION |
| Friday-Morning (Botnet) | Config 7: World Model Plus Temporal | 4.76% [1.3-15.8] | 0.50% [0.1-1.8] | 0.90% | 1.170% [0.86-1.59] | 0.4847 | 0.0945 | SUPPORTED_IN_DISTRIBUTION |
| Friday-Morning (Botnet) | Config 8: Full Research Correlation | 0.00% [0.0-7.6] | 0.00% [0.0-0.9] | 0.00% | 1.375% [1.03-1.82] | 0.5332 | 0.1083 | SUPPORTED_IN_DISTRIBUTION |
| Friday-Morning (Botnet) | Config 9: Full Research Correlation w/o World Model | 12.20% [5.3-25.5] | 1.24% [0.5-2.9] | 2.25% | 1.053% [0.76-1.45] | 0.5441 | 0.1122 | SUPPORTED_IN_DISTRIBUTION |
| Friday-Morning (Botnet) | Config 10: Simple Statistical Baseline | 6.98% [2.4-18.6] | 0.74% [0.2-2.2] | 1.35% | 1.170% [0.86-1.59] | 0.4229 | 0.0902 | SUPPORTED_IN_DISTRIBUTION |
| Thursday-Infil (Infiltration) | Config 1: World Model Only | 0.00% [0.0-2.3] | 0.00% [0.0-5.2] | 0.00% | 0.706% [0.61-0.82] | 0.7072 | 0.0058 | SUPPORTED_IN_DISTRIBUTION |
| Thursday-Infil (Infiltration) | Config 2: Sentinel Only | 0.00% [0.0-1.8] | 0.00% [0.0-5.2] | 0.00% | 0.900% [0.78-1.03] | 0.5003 | 0.0033 | SUPPORTED_IN_DISTRIBUTION |
| Thursday-Infil (Infiltration) | Config 3: Temporal Signal Only | 0.95% [0.3-2.8] | 4.29% [1.5-11.9] | 1.55% | 1.378% [1.23-1.54] | 0.5296 | 0.0039 | SUPPORTED_IN_DISTRIBUTION |
| Thursday-Infil (Infiltration) | Config 4: Adaptive Baseline Only | 1.74% [0.7-4.4] | 5.71% [2.2-13.8] | 2.67% | 0.992% [0.87-1.13] | 0.7337 | 0.0075 | SUPPORTED_IN_DISTRIBUTION |
| Thursday-Infil (Infiltration) | Config 5: Behaviour Plus Temporal | 0.00% [0.0-1.5] | 0.00% [0.0-5.2] | 0.00% | 1.136% [1.01-1.28] | 0.4481 | 0.0028 | SUPPORTED_IN_DISTRIBUTION |
| Thursday-Infil (Infiltration) | Config 6: Behaviour Plus Adaptive Baseline | 0.16% [0.1-0.3] | 14.29% [8.0-24.3] | 0.31% | 27.973% [27.39-28.56] | 0.4666 | 0.0031 | SUPPORTED_IN_DISTRIBUTION |
| Thursday-Infil (Infiltration) | Config 7: World Model Plus Temporal | 0.00% [0.0-1.8] | 0.00% [0.0-5.2] | 0.00% | 0.930% [0.81-1.06] | 0.7072 | 0.0059 | SUPPORTED_IN_DISTRIBUTION |
| Thursday-Infil (Infiltration) | Config 8: Full Research Correlation | 0.00% [0.0-2.6] | 0.00% [0.0-5.2] | 0.00% | 0.632% [0.54-0.74] | 0.642 | 0.0046 | SUPPORTED_IN_DISTRIBUTION |
| Thursday-Infil (Infiltration) | Config 9: Full Research Correlation w/o World Model | 0.00% [0.0-1.5] | 0.00% [0.0-5.2] | 0.00% | 1.119% [0.99-1.26] | 0.4971 | 0.0031 | SUPPORTED_IN_DISTRIBUTION |
| Thursday-Infil (Infiltration) | Config 10: Simple Statistical Baseline | 4.18% [2.9-6.1] | 35.71% [25.5-47.4] | 7.49% | 2.514% [2.32-2.73] | 0.6919 | 0.0218 | SUPPORTED_IN_DISTRIBUTION |

## 2. CTU-13 Full Scenario Results (Dual Protocol)

| Scenario | Protocol | Configuration | Precision | Recall | F1 | FPR | ROC_AUC | Domain_Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Scenario 5 | Botnet vs Normal | Config 1: World Model Only | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal | Config 2: Sentinel Only | 50.00% | 1.10% | 2.15% | 4.545% | 0.4461 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal | Config 3: Temporal Signal Only | 20.00% | 1.10% | 2.08% | 18.182% | 0.1001 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal | Config 4: Adaptive Baseline Only | 100.00% | 5.49% | 10.42% | 0.000% | 0.7393 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal | Config 5: Behaviour Plus Temporal | 20.00% | 1.10% | 2.08% | 18.182% | 0.0999 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal | Config 6: Behaviour Plus Adaptive Baseline | 88.57% | 34.07% | 49.21% | 18.182% | 0.7483 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal | Config 7: World Model Plus Temporal | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal | Config 8: Full Research Correlation | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal | Config 9: Full Research Correlation w/o World Model | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal | Config 10: Simple Statistical Baseline | 33.33% | 1.10% | 2.13% | 9.091% | 0.7318 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal+Background | Config 1: World Model Only | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal+Background | Config 2: Sentinel Only | 7.69% | 0.42% | 0.80% | 1.130% | 0.482 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal+Background | Config 3: Temporal Signal Only | 18.18% | 0.42% | 0.82% | 0.424% | 0.5144 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal+Background | Config 4: Adaptive Baseline Only | 0.00% | 0.00% | 0.00% | 0.000% | 0.493 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal+Background | Config 5: Behaviour Plus Temporal | 12.50% | 0.21% | 0.41% | 0.330% | 0.5091 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal+Background | Config 6: Behaviour Plus Adaptive Baseline | 10.00% | 0.42% | 0.81% | 0.848% | 0.4977 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal+Background | Config 7: World Model Plus Temporal | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal+Background | Config 8: Full Research Correlation | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal+Background | Config 9: Full Research Correlation w/o World Model | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 5 | Botnet vs Normal+Background | Config 10: Simple Statistical Baseline | 8.33% | 0.42% | 0.80% | 1.036% | 0.4714 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal | Config 1: World Model Only | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal | Config 2: Sentinel Only | 100.00% | 1.61% | 3.17% | 0.000% | 0.4291 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal | Config 3: Temporal Signal Only | 50.00% | 1.08% | 2.11% | 6.061% | 0.4774 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal | Config 4: Adaptive Baseline Only | 100.00% | 1.08% | 2.13% | 0.000% | 0.0699 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal | Config 5: Behaviour Plus Temporal | 33.33% | 0.54% | 1.06% | 6.061% | 0.5005 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal | Config 6: Behaviour Plus Adaptive Baseline | 0.00% | 0.00% | 0.00% | 0.000% | 0.0349 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal | Config 7: World Model Plus Temporal | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal | Config 8: Full Research Correlation | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal | Config 9: Full Research Correlation w/o World Model | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal | Config 10: Simple Statistical Baseline | 33.33% | 0.54% | 1.06% | 6.061% | 0.038 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal+Background | Config 1: World Model Only | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal+Background | Config 2: Sentinel Only | 40.91% | 0.88% | 1.71% | 1.163% | 0.5143 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal+Background | Config 3: Temporal Signal Only | 55.56% | 2.92% | 5.55% | 2.147% | 0.4914 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal+Background | Config 4: Adaptive Baseline Only | 99.85% | 64.69% | 78.51% | 0.089% | 0.9234 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal+Background | Config 5: Behaviour Plus Temporal | 56.10% | 2.24% | 4.30% | 1.610% | 0.4689 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal+Background | Config 6: Behaviour Plus Adaptive Baseline | 40.32% | 4.86% | 8.68% | 6.619% | 0.6737 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal+Background | Config 7: World Model Plus Temporal | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal+Background | Config 8: Full Research Correlation | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal+Background | Config 9: Full Research Correlation w/o World Model | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 11 | Botnet vs Normal+Background | Config 10: Simple Statistical Baseline | 99.88% | 82.39% | 90.30% | 0.089% | 0.9815 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal | Config 1: World Model Only | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal | Config 2: Sentinel Only | 100.00% | 1.85% | 3.64% | 0.000% | 0.477 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal | Config 3: Temporal Signal Only | 14.29% | 0.93% | 1.74% | 6.818% | 0.2311 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal | Config 4: Adaptive Baseline Only | 0.00% | 0.00% | 0.00% | 0.000% | 0.6102 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal | Config 5: Behaviour Plus Temporal | 16.67% | 0.93% | 1.75% | 5.682% | 0.3261 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal | Config 6: Behaviour Plus Adaptive Baseline | 100.00% | 7.41% | 13.79% | 0.000% | 0.6765 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal | Config 7: World Model Plus Temporal | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal | Config 8: Full Research Correlation | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal | Config 9: Full Research Correlation w/o World Model | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal | Config 10: Simple Statistical Baseline | 66.67% | 1.85% | 3.60% | 1.136% | 0.428 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal+Background | Config 1: World Model Only | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal+Background | Config 2: Sentinel Only | 4.55% | 0.90% | 1.50% | 1.020% | 0.5172 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal+Background | Config 3: Temporal Signal Only | 10.94% | 2.09% | 3.51% | 0.923% | 0.5013 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal+Background | Config 4: Adaptive Baseline Only | 0.00% | 0.00% | 0.00% | 0.308% | 0.4952 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal+Background | Config 5: Behaviour Plus Temporal | 12.68% | 2.69% | 4.43% | 1.004% | 0.5415 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal+Background | Config 6: Behaviour Plus Adaptive Baseline | 12.74% | 5.97% | 8.13% | 2.218% | 0.5112 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal+Background | Config 7: World Model Plus Temporal | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal+Background | Config 8: Full Research Correlation | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal+Background | Config 9: Full Research Correlation w/o World Model | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 12 | Botnet vs Normal+Background | Config 10: Simple Statistical Baseline | 2.33% | 0.60% | 0.95% | 1.360% | 0.4256 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal | Config 1: World Model Only | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal | Config 2: Sentinel Only | 0.00% | 0.00% | 0.00% | 7.143% | 0.3214 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal | Config 3: Temporal Signal Only | 0.00% | 0.00% | 0.00% | 14.286% | 0.6429 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal | Config 4: Adaptive Baseline Only | 100.00% | 50.00% | 66.67% | 0.000% | 0.9286 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal | Config 5: Behaviour Plus Temporal | 0.00% | 0.00% | 0.00% | 14.286% | 0.6429 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal | Config 6: Behaviour Plus Adaptive Baseline | 33.33% | 100.00% | 50.00% | 28.571% | 0.8571 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal | Config 7: World Model Plus Temporal | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal | Config 8: Full Research Correlation | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal | Config 9: Full Research Correlation w/o World Model | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal | Config 10: Simple Statistical Baseline | 0.00% | 0.00% | 0.00% | 0.000% | 0.8214 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal+Background | Config 1: World Model Only | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal+Background | Config 2: Sentinel Only | 0.00% | 0.00% | 0.00% | 1.003% | 0.5797 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal+Background | Config 3: Temporal Signal Only | 0.00% | 0.00% | 0.00% | 0.502% | 0.5619 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal+Background | Config 4: Adaptive Baseline Only | 0.00% | 0.00% | 0.00% | 0.401% | 0.1836 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal+Background | Config 5: Behaviour Plus Temporal | 12.50% | 16.67% | 14.29% | 0.351% | 0.5936 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal+Background | Config 6: Behaviour Plus Adaptive Baseline | 0.00% | 0.00% | 0.00% | 1.053% | 0.2273 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal+Background | Config 7: World Model Plus Temporal | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal+Background | Config 8: Full Research Correlation | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal+Background | Config 9: Full Research Correlation w/o World Model | 0.00% | 0.00% | 0.00% | 0.000% | 0.5 | UNSUPPORTED_DOMAIN |
| Scenario 10 | Botnet vs Normal+Background | Config 10: Simple Statistical Baseline | 0.00% | 0.00% | 0.00% | 3.761% | 0.2177 | UNSUPPORTED_DOMAIN |

## 3. Negative Controls & Permutation Testing (100 Permutations)

| Session | Configuration | Clean_AUC | Permuted_Mean_AUC | Permuted_Std_AUC | Permuted_95%_CI | P_Value | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Friday-Morning (Botnet) | Config 1: World Model Only | 0.4874 | 0.5014 | 0.0148 | [0.469, 0.528] | 0.82 | PASS (COLLAPSED TO NULL 0.50) |
| Friday-Morning (Botnet) | Config 3: Temporal Signal Only | 0.4559 | 0.5016 | 0.0168 | [0.470, 0.534] | 1.0 | PASS (COLLAPSED TO NULL 0.50) |
| Friday-Morning (Botnet) | Config 4: Adaptive Baseline Only | 0.5002 | 0.5014 | 0.0144 | [0.473, 0.530] | 0.49 | PASS (COLLAPSED TO NULL 0.50) |
| Friday-Morning (Botnet) | Config 5: Behaviour Plus Temporal | 0.5167 | 0.5005 | 0.0179 | [0.465, 0.533] | 0.18 | PASS (COLLAPSED TO NULL 0.50) |
| Friday-Morning (Botnet) | Config 8: Full Research Correlation | 0.5332 | 0.4996 | 0.0129 | [0.472, 0.521] | 0.0 | PASS (COLLAPSED TO NULL 0.50) |
| Friday-Morning (Botnet) | Config 10: Simple Statistical Baseline | 0.4229 | 0.501 | 0.0145 | [0.474, 0.526] | 1.0 | PASS (COLLAPSED TO NULL 0.50) |
| Thursday-Infil (Infiltration) | Config 1: World Model Only | 0.7072 | 0.4987 | 0.0311 | [0.443, 0.565] | 0.0 | PASS (COLLAPSED TO NULL 0.50) |
| Thursday-Infil (Infiltration) | Config 3: Temporal Signal Only | 0.5296 | 0.495 | 0.0326 | [0.444, 0.562] | 0.16 | PASS (COLLAPSED TO NULL 0.50) |
| Thursday-Infil (Infiltration) | Config 4: Adaptive Baseline Only | 0.7337 | 0.491 | 0.0345 | [0.424, 0.570] | 0.0 | PASS (COLLAPSED TO NULL 0.50) |
| Thursday-Infil (Infiltration) | Config 8: Full Research Correlation | 0.642 | 0.4998 | 0.0324 | [0.427, 0.574] | 0.0 | PASS (COLLAPSED TO NULL 0.50) |

## 4. Base-Rate Operational Fallacy Projections

| Session | Configuration | Assumed_Prevalence | Prevalence_Ratio | Effective_Precision | Daily_Total_Alerts | Daily_False_Alerts | FP_to_TP_Ratio |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Friday-Morning (Botnet) | Config 5: Behaviour Plus Temporal | 1 in 1,000 | 0.001 | 0.087 | 8479 | 8472 | 1144.8 |
| Friday-Morning (Botnet) | Config 5: Behaviour Plus Temporal | 1 in 10,000 | 0.0001 | 0.009 | 8480 | 8479 | 11458.3 |
| Friday-Morning (Botnet) | Config 5: Behaviour Plus Temporal | 1 in 99,999 | 1e-05 | 0.001 | 8480 | 8480 | 114593.4 |
| Friday-Morning (Botnet) | Config 8: Full Research Correlation | 1 in 1,000 | 0.001 | 0.0 | 13736 | 13736 | 13736250.0 |
| Friday-Morning (Botnet) | Config 8: Full Research Correlation | 1 in 10,000 | 0.0001 | 0.0 | 13749 | 13749 | 13748625.0 |
| Friday-Morning (Botnet) | Config 8: Full Research Correlation | 1 in 99,999 | 1e-05 | 0.0 | 13750 | 13750 | 13749862.5 |
