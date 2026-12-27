# TRINETRA Phase 6.6.2 — IPv4/IPv6 & Multi-Dataset Domain Compatibility Report

**Module:** `src/shield_rca/world_model/domain_compatibility.py` (`DomainCompatibilityAssessor`, `CompatibilityAssessment`)  
**Empirical Artifact:** `TRINETRA_OOD_AND_UNCERTAINTY_VALIDATION.json`

---

## 1. Domain Mismatch Diagnosis

Phase 6.6.1 live passive monitoring on consumer Wi-Fi (`MON-6C84784925`) showed heavy IPv6 (`226 / 333` flows in the 5-minute capture; high IPv6/QUIC/NAT64 presence across 7,495 flows) and zero/sub-microsecond single-packet bursts. Candidate `D1`/`E1`/`F3_MoE` backbones were trained on IPv4 CICFlowMeter corpora (`CIC-IDS2017` and `CSE-CIC-IDS2018`, with `26–34` constant/zeroed training features) or native `65-D` CTU-13 NetFlow schemas (`D4`, `E3_*_ctu13`). Feeding IPv6-heavy consumer Wi-Fi or mismatched CTU-13 vectors into 280-D models without domain compatibility gating caused confident false warnings (`95.92%` high-risk rate).

---

## 2. Domain Compatibility & OOD Classification Logic

`DomainCompatibilityAssessor` evaluates each prepared feature vector + preprocessing diagnostics (`ood_dim_fraction_gt3`, `clip_fraction`, `constant_drift_count`) and live metadata (`ipv6_fraction`, `nat64_fraction`, `zero_duration_fraction`, `has_valid_timestamps`):

1. **`COMPATIBLE`:** Low OOD dimensionality (`|z| > 3` fraction <= threshold), aligned feature schema, zero severe constant-column drift, valid timestamps.
2. **`SHIFTED_COMPATIBLE`:** Moderate distribution drift (`SHIFTED_COMPATIBLE`) — uncertainty penalty applied (`domain_compatibility < 1.0`) and confidence capped.
3. **`OOD_DOMAIN_SHIFT`:** Severe `|z| > 3` tail density, extreme clip saturation, or structural constant-column drift — forces abstention (`force_abstain = True`, `Insufficient evidence`) regardless of neural probability.
4. **`UNSUPPORTED_DOMAIN`:** Schema/domain boundary mismatch (e.g., CTU-13 `65-D` vs Domain A `280-D`, or predominantly IPv6/NAT64 live stream without matching trained encoder) — forces abstention.
5. **Wall-Clock Horizon Guard:** Multi-horizon pre-onset outputs (`30s`, `60s`, `120s`, `300s`) are strictly set to `None` (`N/A`) whenever `has_valid_timestamps` is `False` (including `CIC-IDS2017` and unlabeled live sessions).

---

## 3. Measured Live Wi-Fi Domain & Abstention Distribution (n = 811 States)

| Compatibility Class | Count | Share (%) | Action / Gate Outcome |
|---|---:|---:|---|
| `OOD_DOMAIN_SHIFT` | `603` | `74.35%` | Abstain (`Insufficient evidence`) |
| `UNSUPPORTED_DOMAIN` | `63` | `7.77%` | Abstain (`Insufficient evidence`) |
| `SHIFTED_COMPATIBLE` | `145` | `17.88%` | Confidence-capped conservative evaluation |

### Gate Decision Summary Across 811 Live States
- `Insufficient evidence` (Abstention): `671` (`82.74%`)
- `Observe`: `57` (`7.03%`)
- `Investigate`: `50` (`6.17%`)
- `Normal`: `17` (`2.10%`)
- `Elevated risk`: `13` (`1.60%`)
- `High-risk warning`: `3` (`0.37%`, down from `4,139 / 4,315 = 95.92%` in Phase 6.6.1)
- `ood_detected_count`: `710` (`87.55%`), `ood_score_mean = 0.5298`, `domain_compatibility_mean = 0.3548`, `evidence_reliability_mean = 0.584`, `wallclock_hazards_disabled_all_none = True`.

### Network Topology UI Improvement
`src/pages/NetworkTopologyPage.jsx` adds explicit `ALL | IPv4 | IPv6` filters, `All labels` toggle, and compact adaptive node radii (`<= 8px` above 24 nodes) with hover/selection inspection so dense multi-stack captures remain legible without overlapping labels (`artifacts/phase6_6_2_screenshots/04_network_topology_filters.png`).
