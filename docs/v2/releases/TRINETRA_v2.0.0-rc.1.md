# TRINETRA v2.0.0-rc.1 — Predictive Cyber Defence & Governed Self-Healing Research Platform

> **Pre-Release Research Candidate (`v2.0.0-rc.1`)**  
> This is a **research release candidate**, not a production EDR, commercial antivirus replacement, or fully autonomous physical-host defence system. `SAFE_MODE=True` is enforced and `main` / `v1.0.0` remain unchanged.

## Release Overview

**TRINETRA v2.0.0-rc.1** extends TRINETRA v1.0 (`SIH26153`) from a predictive network-defence console into a unified, domain-separated, research-oriented cyber-defence and governed self-healing platform following:

```text
Observe → Understand → Predict → Explain → Plan → Authorize → Act → Verify → Recover → Learn
```

## Major Improvements Since `v1.0.0`

- **9 New v2.0 Backend Packages** (`src/shield_rca/v2/`): `endpoint`, `malware`, `firewall`, `code_security`, `system_recovery`, `containment`, `backup_recovery`, `action_world_model`, `cyberheal_v2`.
- **75 Frontend Pages** (expanded from `18` in v1.0; `1,676` Vite build modules, `0` build errors).
- **265 HTTP Method-Path Operations** across `260` OpenAPI paths (expanded from `126` in v1.0).
- **Unified CyberHeal v2.0 Orchestration:** `14` deterministic roles with zero duplicated agents and `14/14` controlled scenarios (`A–N`) passing.
- **Cyber Digital Twin & Action-Conditioned World Model (Research Only):** Paired simulated benchmark across `128` episode-grouped records (`0` overlap): `B0 Persistence MAE: 0.05469`, `B2 State-Only MAE: 0.06649`, **`B2 State+Action Ridge MAE: 0.00805` (`85.27%` error reduction vs. `B0` on simulated transitions)**.
- **Test Isolation & Safety Hardening:** `protected_guard.py` (`build_isolated_test_env()`) prevents tests and browser audits from mutating operational SQLite records.

## Verified Release Evidence

| Check | Result |
|---|---|
| Full isolated regression suite (`pytest -q`, Phase 8.0 baseline, unchanged source) | **`633 passed, 0 failed, 0 skipped`** (`228.79s`, `DB_UNCHANGED_BY_PYTEST=True`) |
| Production frontend build (`npm run build`) | Passed (`1,676` modules, `0` errors) |
| Frontend audit coverage | `75/75` pages verified across phase batches (`0` console/page/API>=400 errors) |
| Launcher preflight (`START_TRINETRA.bat -CheckOnly`) | Exit `0` (`incidents=257`, `tables=12`, `chain_valid=True`) |
| Protected artifacts (`SHA-256`) | `9/9` verified against `docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json` |
| Secret regex scan on release diff | `0` hits |

## Hardware Requirements

- **Minimum (CPU runtime & UI):** Windows 10/11, Python `3.10–3.12`, Node.js `18+`, `8+ GB` RAM (`16 GB` recommended).
- **Optional (GPU research training):** NVIDIA CUDA GPU (`6 GB` VRAM tested on RTX 3050 Laptop GPU) + `>= 15 GB` free disk space on `C:`.

## Installation

See [docs/v2/installation/INSTALLATION_GUIDE.md](../installation/INSTALLATION_GUIDE.md) for complete setup, environment configuration, and isolated test commands.

## Known Limitations & Research-Only Status

- **Physical-host remediation disabled (`HOST_DISABLED`):** firewall edits, malware removal, OS SFC/DISM repairs, and physical-host isolation remain disabled.
- **Level 4 autonomous defence locked (`DESIGN_ONLY_DISABLED`).**
- **World Model candidates unpromoted (`0/25`):** Phase 7.8 `85.27%` error reduction applies strictly to deterministic simulated transitions, not real-world detection accuracy or enterprise remediation effectiveness.
- **GPU neural `H1–H3` training deferred** (`C:` free space below `15 GB` safety gate).
- **Local backups are not immutable / ransomware-proof.**
- **External tools unconfigured/unavailable:** `bandit`, `semgrep`, `gitleaks`, `pip-audit`, `ruff`, `eslint`, `defender_for_endpoint`, `enterprise_nac_provider`, `encrypted_external_repo`, `immutable_cloud_lock`.

## Responsible Use

Use TRINETRA only on networks, systems, and codebases you own or are explicitly authorized to assess. Never promote unvalidated experimental models into production blocking workflows.

## Feedback & Contributions

Open an issue or pull request against `develop` referencing the `v2.0.0-rc.1` release tag and reproducible steps using isolated fixtures.
