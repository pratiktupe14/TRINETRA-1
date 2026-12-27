# TRINETRA v2.0 — Development Roadmap (`develop` Branch)

**Stable Baseline:** `v1.0.0` (branch `main`, commit `12199be`)  
**Active Development Branch:** `develop`  
**Status:** **PLANNED — Phase 7.0+ capabilities have NOT been implemented yet.**  
**Safety Policy:** `SAFE_MODE=True` remains mandatory throughout development until explicit safety gates pass for each capability.

---

## Planned Development Phases

| Phase | Development Objective | Status |
|---|---|---|
| **7.0** | Advanced architecture and isolated testing laboratory | Planned (Not Started) |
| **7.1** | Endpoint monitoring and device intelligence | Planned (Not Started) |
| **7.2** | Malware detection and antivirus integration | Planned (Not Started) |
| **7.3** | Governed real firewall blocking | Planned (Not Started) |
| **7.4** | Automatic vulnerable source-code repair | Planned (Not Started) |
| **7.5** | Application and operating-system recovery | Planned (Not Started) |
| **7.6** | Managed infected-device isolation | Planned (Not Started) |
| **7.7** | Backup and ransomware recovery | Planned (Not Started) |
| **7.8** | Action-conditioned World Model and Cyber Digital Twin | Planned (Not Started) |
| **7.9** | Autonomous CyberHeal coordination and safety validation | Planned (Not Started) |
| **8.0** | TRINETRA v2.0 release assessment | Planned (Not Started) |

---

## Governance & Promotion Rules for v2.0

1. All Phase 7.0–7.9 work occurs strictly on `develop` (or feature branches targeting `develop`); `main` stays frozen at verified stable releases.
2. No destructive host actions, real firewall modifications, malware execution, or experimental model promotions may occur outside explicitly authorized isolated laboratories.
3. Every phase must pass automated isolated regression testing (`pytest -q`), frontend production build (`npm run build`), security/secret scanning, and SHA-256 baseline preservation checks.
4. Hardware note: On the current workstation, keep heavy training/lab caches on `D:` and monitor `C:` free disk headroom (`8.27 GB` free at v2.0 branch prep) before running large-scale labs or training.
