# TRINETRA — Live Capture Readiness Report (Windows)

**Probe Implementation:** `probe_capture_readiness()` in `src/shield_rca/streaming/live_capture_governance.py`  
**Audit Date & Environment:** Windows 11, Python `3.12.10` (`D:\TRINETRA\TRINETRA-main\.venv`), non-destructive read-only probe.

---

## 1. Measured Windows Diagnostics (`TRINETRA_LIVE_MONITORING_EVALUATION.json`)

| Check | Measured Value | Notes |
|---|---|---|
| **Overall Readiness Status** | `BLOCKED_NO_NPCAP_AND_NON_ADMIN` | Passive OS capture refused cleanly until prerequisites are met (`live_capture_ready = false`). |
| **Python Runtime** | `3.12.10` | `scapy` & `psutil` installed cleanly in `.venv`. |
| **Npcap / WinPcap DLL (`wpcap.dll`)** | `false` (`Not Installed`) | Neither `System32\Npcap\wpcap.dll` nor `SysWOW64\wpcap.dll` exists; `npcap`/`npf` services absent. |
| **Administrator Privilege (`IsUserAnAdmin`)** | `false` (`Standard User`) | Never automatically elevated. |
| **Scapy L2 Socket (`AsyncSniffer`)** | `false` (`_NotAvailableSocket: wpcap.dll missing`) | Raises `RuntimeError: Sniffing and sending packets is not available at layer 2: winpcap is not installed`. |
| **Scapy L3 Socket (`L3WinSocket`)** | `true` (class present, OS raises `OSError`) | Opening raw socket under standard user raises `OSError: Windows native L3 Raw sockets are only usable as administrator ! Please install Npcap to workaround !`. |
| **IPv4 / IPv6 OS Support** | `ipv4_supported = true`, `ipv6_supported = true` | Active interface `Wi-Fi` (`Realtek RTL8852BE WiFi 6`, `Up`, `866.7 Mbps`) + `Loopback Pseudo-Interface 1` carry IPv4 & IPv6. |
| **Eligible Active Adapters** | `2` (`Wi-Fi`, `Loopback Pseudo-Interface 1`) | Total OS interfaces deduplicated cleanly (`Ethernet`, `VPN Unlimited TAP`, `McAfee VPN`, `Bluetooth` currently `Disconnected`). |
| **Startup vs Runtime Resource Gates** | Startup `< 1.00 GB` RAM flagged when `0.62 GB` free; Disk `54.26 GB` free (`>= 2.00 GB` min) | Separate thresholds prevent starting capture under low memory; Runtime gate (`0.40 GB`) governs pause/degradation. |

---

## 2. Classification & Remediation Path

- In compliance with Task 3 & Task 12 ("Do not install kernel drivers, change network adapters, alter system settings or request administrator privileges without separate user authorization"): TRINETRA made **zero** driver or privilege changes.
- To enable live interface capture on this workstation, the user must explicitly install **Npcap** (optional WinPcap API mode or native Npcap) and issue an operator authorization grant via `POST /api/v1/monitor/live/authorize`.
- Until then, TRINETRA classifies live capture readiness as **`IMPLEMENTED — LIVE VALIDATION PENDING`**.
