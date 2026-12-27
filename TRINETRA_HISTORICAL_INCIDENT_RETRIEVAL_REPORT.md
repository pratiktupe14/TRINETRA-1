# TRINETRA Phase 6.8.1 — Historical Incident Similarity Retrieval Report

**Date:** 2026-12-18  
**Component:** `src/shield_rca/cyberheal/experience_intelligence.py` (`IncidentExperienceStore.retrieve_similar`)

---

## 1. Hybrid Similarity Method (Windows Resource-Efficient)

To support fast offline retrieval on a 16 GB Windows laptop without external vector databases or GPU embeddings, TRINETRA combines:
1. **Weighted Structured Similarity (`0.85` weight):** Exact `attack_stage` match (`0.30`), `incident_type` (`0.15`), `asset_criticality` (`0.15`), `severity` (`0.10`), continuous confidence & residual-risk proximity (`0.15`).
2. **Sanitized TF-IDF Cosine Similarity (`0.15` weight):** Unigram+bigram `TfidfVectorizer(max_features=512)` over regex-sanitized incident titles, diagnosis summaries, and responses.
3. **Zero-Leakage & Environment Gates:** Restricts candidate pools by `learning_eligible == True`, `exclude_incident_id`, `max_timestamp`, `allowed_partition`, and `require_compatible_environment == True`.

---

## 2. Empirical Chronological Evaluation (`TRINETRA_LEARNING_SAFETY_VALIDATION.json`)

Evaluated strictly on future holdout queries against a chronological `TRAIN` partition (`ts <= 500.0`, zero temporal leakage):

| Metric | Measured Result | Interpretation |
|---|---:|---|
| **MRR (Mean Reciprocal Rank)** | **`1.0000`** | Top-1 retrieved match matched exact attack stage across 4/4 scenarios (`DOS`, `INFILTRATION`, `BOTNET`, `RECONNAISSANCE`). |
| **Recall@3** | **`1.0000`** | All available same-stage relevant training incidents appeared in top-3 results. |
| **Precision@3** | **`0.5833`** | Categories with only `n=1` or `n=2` matching episodes fill remaining slots out of `K=3` with next-nearest simulated neighbors. |
| **Mean Retrieval Latency** | **`22.815 ms`** | Sub-25 ms CPU latency (`17.439–48.531 ms` inside live workflows). |
| **Cross-Env Leakage** | **`0`** | `ISOLATED_LAB` query (`INC-681-ADV`) returned `0` `SIMULATED` candidates when `ISOLATED_LAB` pool was empty. |

![Chronological Retrieval Metrics](file:///D:/TRINETRA/TRINETRA-main/artifacts/phase6_8_1_charts/02_chronological_retrieval_metrics.png)
