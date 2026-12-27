# TRINETRA Phase 6.8.1 — Governed Incident Experience & Adaptive Learning Schema

**Date:** 2026-12-18  
**Modules:** `src/shield_rca/cyberheal/experience_intelligence.py`, `src/shield_rca/cyberheal/recommendation_registry.py`

---

## 1. Learning Architecture & Non-Mutation Flow

```mermaid
flowchart LR
    CY["CyberHeal Incident Lifecycle"] --> RLM["RLMReflectionEngine (Real TRR/Mode Parsed)"]
    RLM --> GOV{"Learning Quality Governance"}
    GOV -->|"Poisoned / Unverified / Exp-OOD / Dup"| EXCL["Excluded (learning_eligible=False)"]
    GOV -->|"Verified & Clean Provenance"| EXP["IncidentExperienceStore (5 Separated Environments)"]
    EXP --> RET["Hybrid Similarity Retriever (Structured + TF-IDF Cosine)"]
    RET -->|"Compatible Env Only (Advisory Context)"| RCA["CausorAgent & PlannerAgent"]
    EXP --> EFF["ResponseEffectivenessEngine (Segmented + Wilson 95% CI)"]
    EFF --> ADV["AdaptiveRecommendationEngine (8 Categories)"]
    ADV --> REG["RecommendationRegistry (7 States: DRAFT -> APPROVED/REJECTED/...)"]
    REG -->|"Operator Auth Only (ADVISORY_ONLY=True)"| UI["Human Approvals / Guardian / Analytics UI"]
    REG -.->|"Strictly Forbidden"| BLK["Model Weights / Guardian Rules / Auto-Execute"]
```

---

## 2. Strictly Separated Provenance Environments (`ExperienceEnvironment`)

1. `PRODUCTION_OBSERVATION` — passive live telemetry / verified production observations (`SAFE_MODE=True`).
2. `HISTORICAL_DATASET` — labeled offline dataset replays (CIC-IDS2017 / CSE-CIC-IDS2018 / CTU-13).
3. `SIMULATED` — isolated `SafeSimulationEnvironment` control-plane episodes (`SIM-*`).
4. `ISOLATED_LAB` — disposable `127.0.0.1` loopback HTTP proxy laboratory episodes (`LABEXEC-*`).
5. `EXPERIMENTAL_UNVERIFIED` — unpromoted experimental ML predictions (`C`, `D`, `E`, `F`) or OOD/abstained outputs (permanently marked `learning_eligible=False`).

---

## 3. Canonical `IncidentExperience` Record Fields

Each persisted JSONL record carries: `experience_id`, `incident_id`, `incident_type`, `evidence_provenance`, `target_host`, `asset_criticality`, `attack_stage`, `severity`, `diagnosis_status`, `diagnosis_confidence`, `proposed_response`, `guardian_decision`, `human_approval`, `execution_environment`, `response_outcome`, `verification_status`, `verification_evidence`, `residual_risk`, `threat_reduction_ratio`, `rolled_back`, `operator_feedback`, `model_version`, `policy_version`, `timestamp`, `learning_eligible`, `ineligibility_reason`, `description_sanitized`, `content_fingerprint`, and `partition_tag` (`TRAIN`/`EVAL`).
