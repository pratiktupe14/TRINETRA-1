# TRINETRA v2.0.0 — Predictive Cyber Defence & Governed Self-Healing Research Platform

> **Stable Research Release (`v2.0.0`)**  
> TRINETRA v2.0.0 is an offline-first **cybersecurity research platform**. It is **not** a commercial antivirus replacement, production EDR, or autonomous physical-host defence system. `SAFE_MODE=True` is enforced, physical-host remediation is `HOST_DISABLED`, and Level 4 autonomous defence is `DESIGN_ONLY_DISABLED`.

## Release Overview

**TRINETRA v2.0.0** consolidates Phases 7.0–8.3 into the stable research release on `main`, expanding TRINETRA v1.0 (`SIH26153`) with modular endpoint, malware, firewall, code security, OS recovery, containment, backup recovery, Cyber Digital Twin, and unified CyberHeal v2.0 orchestration following:

```text
Observe → Understand → Predict → Explain → Plan → Authorize → Act → Verify → Recover → Learn
```

## Major Improvements Since `v1.0.0`

- **9 New v2.0 Backend Packages** (`src/shield_rca/v2/`): `endpoint`, `malware`, `firewall`, `code_security`, `system_recovery`, `containment`, `backup_recovery`, `action_world_model`, and `cyberheal_v2`.
- **75 Frontend Pages** (`src/pages/`, expanded from `18` in v1.0; `1,676` Vite build modules, `0` build errors).
- **265 HTTP Method-Path Operations** across `260` OpenAPI paths (expanded from `126` in v1.0).
- **Unified CyberHeal v2.0 Orchestration:** `14` deterministic roles (zero duplicated agents) and `14/14` controlled scenarios (`A–N`) passing.
- **Cyber Digital Twin & Action-Conditioned World Model (Simulated Research):** Paired benchmark across `128` episode-grouped simulated records (`0` overlap): `B0 Persistence MAE: 0.05469`, `B2 State-Only MAE: 0.06649`, **`B2 State+Action Ridge MAE: 0.00805` (`85.27%` MAE reduction vs. `B0` on simulated transitions)**.
- **Test Isolation & Integrity Guard:** `src/shield_rca/v2/protected_guard.py` (`build_isolated_test_env()`) keeps tests and browser audits isolated from operational SQLite records.

## Fresh Phase 8.3 Verification Results

| Check | Verified Result |
|---|---|
| Full isolated `pytest -q` regression suite | **`633 passed, 0 failed, 0 skipped`** (`216.44s`, `42` benign `sklearn` Ridge warnings, `DB_UNCHANGED=True`) |
| Production frontend build (`npm run build`) | Passed (`1,676` modules, `0` errors, `10.70s`) |
| Launcher preflight (`START_TRINETRA.bat -CheckOnly`) | Exit `0` (`incidents=257`, `tables=12`, `chain_valid=True`, ports `8000`/`5173` available) |
| Frontend audit coverage | `75/75` pages verified across phase batches (`0` console/page/API>=400 errors) |
| Protected artifacts (`SHA-256`) | **`9/9`** matched `docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json` |
| Operational DB integrity | `PRAGMA integrity_check=ok`, `257` incidents |

## Installation (Repository Root)

```powershell
git clone https://github.com/pratiktupe14/TRINETRA-1.git
cd TRINETRA-1

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

npm install
npm run build

.\START_TRINETRA.bat -CheckOnly
.\START_TRINETRA.bat
```

See [docs/v2/installation/INSTALLATION_GUIDE.md](../installation/INSTALLATION_GUIDE.md) for environment variables and isolated test execution.

## Capability Boundaries & Known Limitations

- **Operational read-only:** OS/CPU/RAM/disk/service collectors, passive metadata-only Npcap/Scapy monitoring, Windows Defender & Firewall posture reads, local AST SAST & secret redaction.
- **Fixture- / lab-verified:** Code patch & rollback, app restart/config/file recovery, disposable loopback peer HTTP containment & reintegration, writable local SHA-256 backup/restore (not immutable / ransomware-proof).
- **Simulated / research-only:** Action-Conditioned `B2` Ridge (`128` simulated paired records; not attack detection accuracy or real-world remediation effectiveness) and `25` unpromoted shadow World Model entries (`0/25` promoted).
- **Deferred / unavailable / disabled:** GPU neural `H1–H3` training deferred (`C:` free space `< 15 GB`); physical-host remediation, firewall writes, malware removal, OS SFC/DISM repairs, and physical-host isolation `HOST_DISABLED`; Level 4 autonomous defence locked `DESIGN_ONLY_DISABLED`; external CLIs (`bandit`, `semgrep`, `gitleaks`, `pip-audit`, `ruff`, `eslint`) and enterprise providers (`defender_for_endpoint`, NAC, encrypted/immutable backup) unavailable or unconfigured.

## Responsible Use

Use TRINETRA only on networks, systems, and codebases you own or are explicitly authorized to assess. Never commit credentials, raw datasets, PCAPs, operational SQLite databases, or model checkpoints.
