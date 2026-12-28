# TRINETRA v3.0 — Frontend Migration Plan (`75` Existing Pages)

- **Existing Inventory (`src/pages/`):** **`75` React 18 pages** (`18` core SOC pages + `57` v2.0 domain pages across `endpoint` [7], `malware` [4], `firewall` [6], `code_security` [8], `system_recovery` [6], `containment` [5], `backup_recovery` [6], `action_world_model` [7], `cyberheal_v2` [8]).
- **Build Status:** Verified fresh `npm run build` (`1,676` modules, `0` errors, `15.30s`).
- **v3.0 Strategy:** Reuse all `75` existing pages incrementally (do NOT rebuild the UI); add views only for genuinely new v3.0 domains (`identity`, `cloud`, `vulnerability_mgmt`, `edr_xdr`, `threat_intel_kb`, `causal_lab`) during Phases 9.4–9.20 while preserving enterprise light theme and explicit `READ_ONLY` / `SIMULATED` / `HOST_DISABLED` badges.
