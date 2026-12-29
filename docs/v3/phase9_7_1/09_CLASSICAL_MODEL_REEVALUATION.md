# 09 — Statistical Baselines & Classical ML Re-Evaluation

## CIC-IDS2017 280-D (`Wednesday` Unseen Attack Day, `n=3,000`, `pos=80`, `val_benign_p95`)

| Model | Family | ROC-AUC | PR-AUC | F1 | Precision | Recall | Specificity | FPR |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `B0_Persistence` | STATISTICAL_BASELINE | 0.5084 | 0.037 | 0.0956 | 0.0677 | 0.1625 | 0.9387 | 0.0613 |
| `B1_MedianMAD` | STATISTICAL_BASELINE | 0.6631 | 0.0475 | 0.0792 | 0.0538 | 0.15 | 0.9277 | 0.0723 |
| `B2_EWMA` | STATISTICAL_BASELINE | 0.6051 | 0.0442 | 0.0956 | 0.0677 | 0.1625 | 0.9387 | 0.0613 |
| `B3_Percentile95` | STATISTICAL_BASELINE | 0.7582 | 0.0672 | 0.1471 | 0.0901 | 0.4 | 0.8894 | 0.1106 |
| `B4_Seasonal12` | STATISTICAL_BASELINE | 0.6249 | 0.0445 | 0.0812 | 0.0576 | 0.1375 | 0.9384 | 0.0616 |
| `M1_IsolationForest` | CLASSICAL_ML | 0.7212 | 0.0644 | 0.0915 | 0.0605 | 0.1875 | 0.9202 | 0.0798 |
| `M2_LOF_Novelty` | CLASSICAL_ML | 0.8038 | 0.1529 | 0.1612 | 0.114 | 0.275 | 0.9414 | 0.0586 |
| `M3_OneClassSVM` | CLASSICAL_ML | 0.7718 | 0.2116 | 0.2857 | 0.1981 | 0.5125 | 0.9432 | 0.0568 |
| `M4_PCA_Reconstruction` | CLASSICAL_ML | 0.8028 | 0.1942 | 0.1922 | 0.1265 | 0.4 | 0.9243 | 0.0757 |
| `M11_Ensemble_Classical` | ENSEMBLE_CLASSICAL | 0.8195 | 0.2191 | 0.2065 | 0.1391 | 0.4 | 0.9322 | 0.0678 |

## CTU-13 65-D (`Scenario 2` Unseen Botnet, `n=504`, `pos=406`, `val_benign_p95`)

| Model | Family | ROC-AUC | PR-AUC | F1 | Precision | Recall | Specificity | FPR |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `B0_Persistence` | STATISTICAL_BASELINE | 0.5346 | 0.8258 | 0.1556 | 0.7955 | 0.0862 | 0.9082 | 0.0918 |
| `B1_MedianMAD` | STATISTICAL_BASELINE | 0.6013 | 0.8527 | 0.3654 | 0.9029 | 0.2291 | 0.898 | 0.102 |
| `B2_EWMA` | STATISTICAL_BASELINE | 0.4892 | 0.8011 | 0.119 | 0.8387 | 0.064 | 0.949 | 0.051 |
| `B3_Percentile95` | STATISTICAL_BASELINE | 0.8213 | 0.9296 | 0.4115 | 0.9386 | 0.2635 | 0.9286 | 0.0714 |
| `B4_Seasonal12` | STATISTICAL_BASELINE | 0.4053 | 0.7627 | 0.2711 | 0.6699 | 0.17 | 0.6531 | 0.3469 |
| `M1_IsolationForest` | CLASSICAL_ML | 0.6166 | 0.8523 | 0.4082 | 0.8516 | 0.2685 | 0.8061 | 0.1939 |
| `M2_LOF_Novelty` | CLASSICAL_ML | 0.8702 | 0.9574 | 0.1376 | 1.0 | 0.0739 | 1.0 | 0.0 |
| `M3_OneClassSVM` | CLASSICAL_ML | 0.7317 | 0.9098 | 0.4326 | 0.9421 | 0.2808 | 0.9286 | 0.0714 |
| `M4_PCA_Reconstruction` | CLASSICAL_ML | 0.6358 | 0.9079 | 0.0147 | 1.0 | 0.0074 | 1.0 | 0.0 |
| `M11_Ensemble_Classical` | ENSEMBLE_CLASSICAL | 0.8239 | 0.9408 | 0.1201 | 0.963 | 0.064 | 0.9898 | 0.0102 |
