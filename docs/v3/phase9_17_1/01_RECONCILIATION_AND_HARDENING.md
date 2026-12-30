# Phase 9.17.1 — Digital Twin Reconciliation, 2D Hardening, Ridge Fix & SBOM

- Total domains audited (read-only): **11**
- Seed entities / relationships in UDT: **14 / 13** (distinct from full source DB dumps)

| Domain | Source DB / Ref | Primary Table | Avail Source Rows | UDT Seed | Fixture Only |
| --- | --- | --- | ---: | ---: | --- |
| `endpoint` | `endpoint_intelligence/trinetra_endpoint_v3.sqlite` | `endpoint_inventory` | 1 | 2 | False |
| `network` | `network_intelligence/trinetra_network_v3.sqlite` | `net_devices` | 572 | 1 | False |
| `identity` | `identity_intelligence/trinetra_identity_v3.sqlite` | `id_identities` | 565 | 2 | True |
| `application` | `application_recovery/trinetra_ar_v3.sqlite` | `ar_applications` | 15 | 1 | False |
| `database` | `application_recovery/trinetra_ar_v3.sqlite` | `ar_scenarios` | 40 | 1 | False |
| `software` | `source_code_intelligence/trinetra_sci_v3.sqlite` | `sci_advisories` | 2 | 1 | False |
| `incident` | `incident_intelligence/trinetra_incident_v3.sqlite` | `ii_incidents` | 1 | 1 | False |
| `backup` | `backup_disaster_recovery/trinetra_bdr_v3.sqlite` | `bdr_repositories` | 6 | 1 | False |
| `recovery` | `cyberheal_orchestration/trinetra_cho_v3.sqlite` | `cho_workflows` | 30 | 2 | False |
| `predictive` | `unified_predictive_intelligence/trinetra_upi_v3.sqlite` | `upi_models` | 57 | 1 | False |
| `business` | `DECLARED_FIXTURE_ONLY` | `none` | 0 | 1 | True |

## Graph Density Benchmarks (p50 / p95)

| Density | Entities | Edges | UI Cap | Build p50/p95 (ms) | BFS p50/p95 (ms) | RSS (MB) |
| --- | ---: | ---: | ---: | --- | --- | ---: |
| `sparse_1x` | 400 | 400 | 200 | 0.95 / 2.66 | 0.13 / 0.147 | 360.46 |
| `medium_3x` | 400 | 1200 | 200 | 2.32 / 2.89 | 0.194 / 0.231 | 362.48 |
| `dense_6x` | 400 | 2400 | 200 | 4.95 / 5.5 | 0.25 / 0.302 | 365.11 |

## 2D Visualization Hardening
- Radial outward label placement with 2-line wrapping (`UdtTopology2dPage.jsx`) eliminates prior truncation.
- Added `<title>` tooltips, search box, domain clustering toggle, progressive node cap (`8..200`), keyboard navigation (`Tab`/`Enter`/`Arrow`), and expandable Entity Inspector.
- Preserved Canvas 3D orbit projection (`CANVAS_3D_PROJECTION_NO_THREEJS_DEP`); 2D remains default; zero GPU/WebGL bloat.

## Ridge Numerical Stability Audit (42 Warnings Eliminated)
- Root cause: `LinearDynamicsBaseline` in `src/shield_rca/world_model/baselines.py` fit unscaled `float32` `(53, 280)` arrays (`const_cols=277`, `rank=2`, `cond=5.99e+15`) via default Cholesky dual kernel solve (`K ~ 7.5e+11 >> alpha=1.0`).
- Measured comparison: `auto_float32` (`1` warning, `mae=1073.106567`) vs `svd_float64` (`0` warnings, `mae=1073.106556`) vs `scaled_svd_f64` (`0` warnings, `mae=1081.072087`).
- Fix applied: internal `float64` + `solver='svd'` in `LinearDynamicsBaseline` (returns `float32` predictions). All 42 warnings eliminated with **zero** global warning suppression and **zero** production checkpoint modifications.

## SBOM `jsonschema` Upgrade
- Installed `jsonschema==4.26.0` inside `.venv` using `D:\TRINETRA\tmp\pip_cache`.
- Structural, Draft-2020-12 JSON Schema contract, and semantic checks are now reported separately.
- External official full CycloneDX/SPDX schemas are **not** cached locally (`external_official_schema_cached=False`).