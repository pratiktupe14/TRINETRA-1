# TRINETRA Phase 6.7.2 — Isolated Cybersecurity Laboratory Architecture

**Date:** 2026-12-18  
**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System (`D:\TRINETRA\TRINETRA-main`)  
**Safety Policy:** Host `SAFE_MODE=True`; Zero OS/firewall changes; Zero external network targets; User-Space `127.0.0.1` Disposable Laboratory

---

## 1. Host Virtualization & Resource Readiness Audit

Evaluated via `audit_host_isolation_capabilities()` (`src/shield_rca/cyberheal/lab_environment.py`) without acquiring administrator privileges or installing software:

| Isolation Technology | Host Availability | Finding | Decision |
|---|---|---|---|
| **Windows Sandbox** | Absent (`WindowsSandbox.exe = False`) | Windows feature not enabled | Not available without admin feature enablement |
| **WSL2 (Linux Subsystem)** | Distro not installed (`wsl --list` error) | Binary stub present only | Not installed; skipped per no-install policy |
| **Docker / Podman / VMs** | Not found (`docker`, `podman`, `VBoxManage`, `qemu` absent) | No container/VM runtime installed | Excluded without admin installation |
| **Available RAM / Disk** | `0.11–0.28 GB` free physical RAM / `15.71 GB` total; `16.84 GB` C: free; `40.64 GB` D: free | Heavy VMs risk OOM pressure | Lightweight user-space loopback chosen |
| **User-Space `127.0.0.1` Disposable Lab** | **Operational (`DisposableCyberLab`)** | Ephemeral loopback sockets, zero admin rights, instant snapshot & teardown | **Selected Laboratory Architecture** |

---

## 2. Laboratory Component Architecture

```mermaid
flowchart LR
    C1["Disposable Test Client (lab-client-legit)"] -->|"Live HTTP GET 127.0.0.1"| GW
    C2["Suspect Test Client (lab-client-suspect)"] -->|"Live HTTP GET 127.0.0.1"| GW
    V["IndependentLabVerifier (External Observer)"] -->|"Independent Probes (Before/After/Rollback)"| GW
    GW["gw-lab-proxy (Isolated Policy Reverse-Proxy Gateway)"] -->|"Forward ALLOW (HTTP 200)"| S1["svc-lab-web (Primary Disposable Service)"]
    GW -->|"Route /peer/* (Blast-Radius Control)"| S2["svc-lab-auth (Unrelated Peer Service)"]
    GW -.->|"403 Blocked / 429 Throttled / 503 Isolated"| C2
    GW --> T["Lab Telemetry Collector + Policy Snapshot"]
    CH["CyberHeal Orchestrator (Guardian -> Approval -> LabExecutionAdapter)"] -->|"Typed LabExecutionRequest (lab_env_id + plan_hash + fence)"| GW
```

### Mandatory Boundary Guarantees
1. **Loopback Socket Isolation:** Every test service (`svc-lab-web`, `svc-lab-auth`) and policy gateway (`gw-lab-proxy`) binds exclusively to `127.0.0.1:0` (ephemeral OS-assigned loopback ports) inside `D:\TRINETRA\tmp\trinetra_lab_<id>`.
2. **Environment & Target Allowlisting:** `LabExecutionAdapter` rejects any `lab_env_id` matching `"PRODUCTION"`, `"HOST"`, or `"SYSTEM"`, and rejects any target outside `{lab-client-suspect, lab-client-legit, svc-lab-web, 127.0.0.1, 127.0.0.10, 127.0.0.25, 127.0.0.50}`.
3. **Zero Host Privilege Escalation:** Zero calls to `netsh`, `iptables`, `powershell`, or service control managers.
4. **Clean Lifecycle Teardown:** `lab.teardown()` shuts down sockets cleanly and removes the disposable workspace directory after every run.
