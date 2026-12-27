# TRINETRA Phase 6.8.2 — Candidate G Architecture & Resource Specification

**Generated:** 2026-12-18 (Phase 6.8.2)  
**Implementation Module:** [candidate_g.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/candidate_g.py)  
**Governance Status:** `RESEARCH_ONLY` / `SHADOW_ONLY` (Strict `SAFE_MODE=True`, zero CyberHeal auto-execution)

---

## 1. Design Philosophy & Parameter Budget Compliance

To stay inside the established laptop budget (`<= 400K` parameters on 280-D Domain A and `<= 260K` on 65-D Domain B; peak GPU VRAM `< 55 MB` on RTX 3050 6 GB), Candidate G reuses verified causal TRINETRA building blocks (`_SemanticStateEncoder`, `CausalDilatedTCNBlock`, `TimeHorizonConditioner`, `compute_causal_stepwise_relative`, `monotonic_cumulative_logits`, `IndependentStatisticalMonitor`, and `DomainCompatibilityAssessor`) while isolating incompatible domains (`280-D` vs `65-D`).

| Variant Family | Architecture Class | Params (`280-D`) | Params (`65-D`) | Objectives Addressed |
|---|---|---:|---:|---|
| **Candidate G1** | `DomainCalibratedBaseline` (`E1`, `E2`, `E3` + `fit_domain_calibrators`) | `384,405` (`E2`) / `382,741` (`E1`) | `230,120` (`E3`) | **Obj B & D:** Per-domain scaler fix (`D2` vs `D3`) + Temperature/Platt/Isotonic calibration + FPR<=10% thresholds |
| **Candidate G2** | `DomainAwareTemporalG2` | **`377,041`** (`Joint A`) / **`331,121`** (`Single`) | **`237,301`** (`CTU-13`) | **Obj A & B:** Domain affine adapters, causal stepwise relative branch, FiLM provenance, causal TCN (`dilations 1,2,4`), decoupled per-domain `delta_mu`/`log_sigma` & `curr_attack_head` |
| **Candidate G3** | `UncertaintyAwareMultiDomainG3` | **`388,966`** (`Joint A` / `Transfer`) | **`249,226`** (`CTU-13`) | **Obj A, B, C & D:** Adds masked monotonic pre-onset hazard head (`30,60,120,300s`), `threat_logvar_head`, MC-dropout epistemic variance, and registered train-only Mahalanobis OOD buffers |

---

## 2. Architectural Data Flow

```mermaid
flowchart TD
    X["Causal Input Window [B, T=8, D] + Mask [B, 8, D] + Provenance [B, 4]"] -->|"Domain Index (CIC17=0 vs CSE18=1) / Native CTU13=65D"| AD["Clamped Domain Affine Adapters (dom_scale, dom_shift)"]
    AD --> SEM["_SemanticStateEncoder (280D: 150/48/66/6/10 -> 160D | 65D: 160D)"]
    X --> REL["Strictly Causal Stepwise Relative Deviations (<= t only)"]
    SEM & REL --> FUSE["Gated Branch Fusion + Provenance FiLM (gamma, beta)"]
    FUSE --> TCN["3x CausalDilatedTCNBlock (hidden=80, dilations 1,2,4, RF=29)"]
    TCN -->|"Obj A"| FH["Per-Domain Forecast Heads (k=1,3,5 delta_mu & log_sigma)"]
    TCN -->|"Obj B"| CH["Current Threat Head (curr_attack_logit)"]
    TCN -->|"Obj C (CSE18 & CTU13 Only)"| HH["Monotonic Cumulative Hazard Head (30, 60, 120, 300s)"]
    TCN & X -->|"Obj D"| UNC["threat_logvar + MC-Dropout + Train-Only Diag Mahalanobis OOD"]
```

---

## 3. Hard Scientific Boundaries Enforced

1. **No Domain Merging:** `280-D` Domain A models and `65-D` Domain B CTU-13 models never concatenate features or share weights.
2. **1:1 Balanced Joint Domain A Sampling:** Within `G2_joint_domain_a` and `G3_joint_domain_a`, CIC-17 (`198,036` anchors) and CSE-18 (`2,835` anchors) are kept in **separate `D1`/`D2` scalers** and sampled **1:1 per epoch** so high-volume flow files cannot drown 30s-bin telemetry.
3. **Unsupported Wall-Clock Masking:** Pre-onset hazard supervision is masked (`e_haz = 0`) on CIC-IDS2017 and strictly marked `N/A` at inference for CIC-IDS2017 and `live_280d`.
