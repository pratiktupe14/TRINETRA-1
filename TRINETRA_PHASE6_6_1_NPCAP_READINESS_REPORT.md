# TRINETRA — Phase 6.6.1 Npcap & Windows Capture Readiness Report

**Phase:** 6.6.1 — Step 1 (Windows Network Capture Compatibility & Npcap Readiness)  
**Final Step 1 Classification:** **`READY_FOR_LIVE_MONITORING`** *(Live capture has NOT been started — awaiting explicit user authorization for Step 2: Five-Minute Live Network Monitoring Validation)*

---

## 1. Installer Provenance & Cryptographic Verification

- **Source URL:** `https://npcap.com/dist/npcap-1.90.exe`
- **Local Installer Path:** `D:\TRINETRA\tmp\npcap-1.90.exe` (`1,325,256` bytes)
- **SHA-256:** `682B57E1C05EF375931975C9D6DED40888F4BFDF9F4B11571E654F962F1199B6`
- **Authenticode Signature Status:** `Valid`
- **Signer Subject:** `CN=Nmap Software LLC, O=Nmap Software LLC, L=Beaverton, S=Oregon, C=US`
- **Issuing Authority:** `DigiCert Trusted G4 Code Signing RSA4096 SHA384 2021 CA1` (Thumbprint `0629C303220B256580AABA536A1A3C060B87E3A2`, Expires `2027-06-10`)
- **Elevation Scope:** Interactive Windows UAC consent was granted **only** to `npcap-1.90.exe` for kernel driver installation. TRINETRA Python/backend processes continue running as a non-administrator standard user (`IsUserAnAdmin = False`).

---

## 2. Verified Npcap Driver, Service & Least-Privilege Settings

| Verification Check | Observed Value | Status |
|---|---|---|
| **Windows Service (`npcap`)** | `Status = Running`, `StartType = System` | **PASS** |
| **`C:\WINDOWS\System32\Npcap\wpcap.dll`** | Present (`FileVersion = 1.10.7`) | **PASS** |
| **`C:\WINDOWS\System32\Npcap\Packet.dll`** | Present (`FileVersion = 1.90`) | **PASS** |
| **`C:\WINDOWS\System32\drivers\npcap.sys`** | Present (`FileVersion = 1.90`) | **PASS** |
| **Least-Privilege (`AdminOnly`)** | `HKLM\...\npcap\Parameters\AdminOnly = 0` (Non-admin passive capture permitted) | **PASS** |
| **WinPcap Compatibility (`WinPcapCompatible`)** | `1` | **PASS** |
| **Loopback Support Flag (`LoopbackSupport`)** | `1` (`DltNull = 1`, `Dot11Support = 0`, `LoopbackAdapter = ""`) | **PASS** |

---

## 3. Verified Scapy Layer-2 / Layer-3 Capture Compatibility

- `scapy.conf.use_pcap = True` (zero missing-libpcap warning).
- `scapy.conf.L2socket = <L2pcapSocket: read/write packets at layer 2 using only libpcap>`
- `scapy.conf.L3socket = <L3pcapSocket: read/write packets at layer 3 using only libpcap>`
- `scapy.conf.L3socket6 = functools.partial(<L3pcapSocket>, filter='ip6')`
- **Non-Admin L2 Handle Test:** `scapy.conf.L2socket(iface='Wi-Fi')` opened and closed cleanly (`L2_open_wifi: OK`) under `IsUserAnAdmin = False`.
- *Note:* `L2socket(iface='Adapter for loopback traffic capture')` is not registered because `LoopbackAdapter` registry value is unset (`""`); passive capture on `Wi-Fi` operates at Layer 2 & Layer 3 without restriction.

---

## 4. Detected Interfaces, IPv4/IPv6 Support & Backend Readiness

### Backend Probe (`probe_capture_readiness()` & `GET /api/v1/monitor/readiness`)
- **HTTP Status:** `200 OK`
- **Readiness Status:** `READY` (`live_capture_ready = True`, `blockers = []`, `safe_mode = True`)
- **IPv4 Support:** `true` | **IPv6 Support:** `true`
- **Resource Headroom at Verification:**
  - Free RAM: `1.63 GB` (Startup gate `>= 1.00 GB`: **PASS**; Runtime gate `>= 0.40 GB`: **PASS**)
  - Free Disk: `46.94 GB` (Startup gate `>= 2.00 GB`: **PASS**)

### Interface Inventory (`8` Deduplicated OS Adapters, `2` Eligible `UP`)

| Interface Name | Status | Speed | IPv4 Address | IPv6 Addresses | Passive Capture Eligible |
|---|---|---:|---|---|---|
| **`Wi-Fi`** | **UP** | `866 Mbps` | `10.155.243.191` | `fe80::2170:1f29:4fde:1738` + `5` global IPv6 | **Yes (`L2_open_wifi = OK`)** |
| **`Loopback Pseudo-Interface 1`** | **UP** | `1073 Mbps` | `127.0.0.1` | `::1` | Yes (`OS UP`, Npcap loopback adapter unbound) |
| `Ethernet` | `DOWN` | `0 Mbps` | `169.254.216.212` | `fe80::b64d:635b:86aa:50ec` | No |
| `Bluetooth Network Connection` | `DOWN` | `3 Mbps` | `169.254.198.201` | `fe80::d950:566f:8d25:6109` | No |
| `McAfee VPN` | `DOWN` | `1000 Mbps` | `169.254.138.197` | `fe80::9efc:cd28:d693:d4ec` | No |
| `VPN Unlimited TAP` | `DOWN` | `1000 Mbps` | `169.254.123.237` | `fe80::f04b:c2b7:6a0e:f7b7` | No |
| `Local Area Connection* 1` | `DOWN` | `0 Mbps` | `169.254.186.180` | `fe80::b4d2:10ef:7833:64a2` | No |
| `Local Area Connection* 2` | `DOWN` | `0 Mbps` | `169.254.70.31` | `fe80::6164:4dda:2956:eda` | No |

---

## 5. Preservation & Safety Verification

- **`SAFE_MODE=True`:** Enforced across all routes and services.
- **Live Capture Started:** `False` (zero packets sniffed/stored; awaiting explicit Step 2 authorization).
- **Protected SHA-256 Hashes (9/9 Verified Bit-Identical):**
  - `artifacts/incidents/cyberheal.db`: `487804D4D0B0FBD9CEB9B436137E838E5816B8F36458C660DF6DE7630114924E`
  - `artifacts/world_model/best_model.pt`: `78ED7A009373E6460F7416FD645E2060513AC165F6CFAD66244D4A519C2565A4`
  - `artifacts/world_model/state_scaler.joblib`: `05C489B7C02EC778657299F566E755C31A002B208FAB299EC8A1579F14D83952`
  - `cand_c candidate_model.pt`: `77ECAC277112416EFBD44C810540644AB81E00E556DE1B57EFF5BC0897296592`
  - `cand_c state_scaler.joblib`: `91C97144E87E14522BCC74B832440A504A74D73DD96DD465703D35BA03BD361E`
  - `D1`: `E86C909AABB313E097580767A7F4BB48947C0F8B03D721D112DE49CA48C2A55B`
  - `D2`: `CD83AF8F335AAE154364E1DF7B7FC5480E6CA4B01D1AFCE23A3D9E8B05F3C34F`
  - `D3`: `4BC157842AAEB181B2D5E2F19F747AE5C77E7B19045B2552F29CAE89EFCBCFC`
  - `D4`: `5EE6BDC4334E64A445660D16B321D4CB35EE0240EB992F30E78B36A9BFDB6C05`
