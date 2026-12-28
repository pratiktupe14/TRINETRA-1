# TRINETRA v3.0 — Feature Gap Analysis

- **Detection Rules:** `SigmaHQ` missing; `Elastic Protection Artifacts` CRC-valid ZIP still carrying `.crdownload` extension pending manual confirmation.
- **Isolated VM Laboratory:** Hardware virtualization disabled in firmware (`VirtFirmware=False`); Docker, Hyper-V, VirtualBox, and VMware not installed.
- **Causal Training Data:** No public dataset contains verified defensive intervention or recovery-outcome labels (`08_defensive_intervention` and `09_recovery_outcome` remain `PLANNED_NOT_GENERATED`).
- **Neural Action-Conditioned Training:** GPU `H1–H3` training deferred pending host system drive headroom (`>= 15 GB` free) and RAM headroom.
- **Missing v3.0 Domains:** Identity/auth anomaly models (`LANL`), cloud infrastructure security (Phase 9.11), unified EDR/XDR correlation (Phase 9.12), immutable off-device backups, and centralized PostgreSQL option.
- **External SAST/SCA CLIs:** `bandit`, `semgrep`, `gitleaks`, `pip-audit`, `ruff`, `eslint` remain unavailable on current host.
