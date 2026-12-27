# TRINETRA v2.0 — Isolated Security Testing Laboratory Plan

## 1. Current Laptop Hardware & Virtualization Audit (Read-Only)
- **CPU:** `12th Gen Intel(R) Core(TM) i5-12450HX` (`8` physical cores / `12` logical processors)
- **RAM:** `15.71 GB` total / **`3.43 GB` free**
- **Storage:** `C:` **`8.27 GB` free**, `D:` **`25.53 GB` free**
- **GPU:** `NVIDIA GeForce RTX 3050 6GB Laptop GPU` (`6,002 MiB` free, Driver `581.86`)
- **Virtualization:** `HypervisorPresent=True`, `vmcompute` Running/Manual, `wsl.exe` present; `vmms` (Hyper-V Manager), `docker`, `VBoxManage`, `vmrun` not installed.

## 2. Feasibility Verdict & Active Phase 7.0 Strategy
- **Guest VM feasibility today:** **CONSTRAINED** (`C:` `8.27 GB` free < `20 GB` recommended VM overhead; `RAM` `3.43 GB` free). Zero OS features installed and zero VM images downloaded in Phase 7.0.
- **Active Phase 7.0 lab mode:** Reuse TRINETRA's disposable application-level `127.0.0.1` loopback proxy lab (`lab_environment.py`, `lab_executor.py`) and `SafeSimulationEnvironment` with temporary SQLite databases under `D:\TRINETRA\tmp\`.

## 3. Future Virtual Machine Lab Specification (Once Storage/RAM Expanded)
- **VM Architecture:** 1× internal-only virtual switch (no bridged host LAN / no internet egress), 1× defender/sensor VM (Ubuntu/Windows, 4 GB RAM, 30 GB sparse disk on `D:`/external SSD), 1× target test VM (2 GB RAM, 20 GB sparse disk).
- **Snapshot & Recovery:** Clean golden snapshot `snap-clean-base` taken prior to each test; automatic revert after every test run.
- **Authorized Target Registration:** Only explicitly registered lab IDs (`lab-target-01`, RFC 5737 / loopback) accepted by `GuardianV2PolicyEngine.register_authorized_target(...)`.
- **Benign Fixtures Only:** EICAR test string (only in Phase 7.2 inside isolated AV test dir, never live malware), synthetic HTTP floods, mocked vulnerable code snippets in temp repos.
