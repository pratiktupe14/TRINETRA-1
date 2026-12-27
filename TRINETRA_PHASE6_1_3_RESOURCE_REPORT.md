# TRINETRA — Phase 6.1.3 Windows Resource & Read-Only Storage Audit Report

**Generated:** 2026-12-09  
**Workspace:** `D:\TRINETRA\TRINETRA-main`  
**Preflight Gate Result:** **`BLOCKED_FOR_FULL_39M_MATERIALIZATION`** *(Automatic deletion prohibited; read-only audit only)*

---

## 1. Live System Resource Measurements

| Resource | Measured Value | Phase 6.1.3 Target | Status |
|---|---|---|---|
| **`C:` Drive Free Space** | **`0.19 GB`** (`162.03 GB` used / `162.22 GB` total) | `>= 15.00 GB` | **FAIL (BLOCKER)** |
| **`D:` Drive Free Space** | **`59.86 GB`** (`252.64 GB` used / `312.50 GB` total) | `>= 15.00 GB` (`~5.91 GB` compact memmap needed) | **PASS** |
| **Available Physical RAM** | **`1.32 GB`** (`91.6%` of `15.71 GB` used) | `>= 4.00 GB` | **FAIL (BLOCKER)** |
| **Windows Swap / Pagefile Free** | `8.88 GB` free (`C:\pagefile.sys` currently `11.593 GB`, blocked from growing by `0.19 GB` `C:` free) | Unconstrained OS commit | **AT RISK** |
| **Dedicated GPU & VRAM** | `NVIDIA GeForce RTX 3050 6GB Laptop GPU` (`5,154.0 MiB` free / `6,143.5 MiB` total VRAM) | `>= 1,024 MiB` free | **PASS** |

---

## 2. Read-Only `C:` Storage Consumer Audit

### A. Top `C:\` Directories & System Files (Excluding `C:\Windows\WinSxS` Hardlinks)
| Path | Measured Size (GB) | Classification |
|---|---:|---|
| `C:\Users` | `61.185` | User profile, Python conda envs, IDE/AI data & caches |
| `C:\ProgramData` | `21.595` | Antivirus (`McAfee`), GPU/vendor packages |
| `C:\Program Files` | `18.159` | Installed Windows applications |
| `C:\pagefile.sys` | `11.593` | Windows virtual memory paging file (system managed) |
| `C:\Program Files (x86)` | `8.826` | Installed 32-bit applications |
| `C:\hiberfil.sys` | `6.286` | Windows hibernation image (`powercfg /h` controlled) |
| `C:\DRIVER` | `4.284` | OEM driver extract archive |
| `C:\$WinREAgent` | `1.749` | Windows Recovery staging |
| `C:\USB_Recovery` | `0.601` | OEM recovery partition files |
| `C:\MinGW` | `0.413` | C/C++ toolchain |

### B. Top `C:\Users\prati` & `C:\ProgramData` Breakdown
| Path | Measured Size (GB) | Safe Cleanup Assessment |
|---|---:|---|
| `C:\ProgramData\McAfee` | `17.418` | Check McAfee quarantine/scan logs or uninstall unused McAfee suite via Windows Apps if Windows Defender is active |
| `C:\Users\prati\Miniconda3` | `12.497` | Run `conda clean --all` (or move/remove unused environments; TRINETRA uses `.venv` and `D:\TRINETRA\.venv_cuda`) |
| `C:\Users\prati\.gemini` | `7.012` | Antigravity IDE (`3.782 GB`) + `antigravity` (`2.311 GB`) + `antigravity-browser-profile` (`0.385 GB`) + backup (`0.140 GB`) — preserve active session; trim only old browser cache / backups manually if desired |
| `C:\Users\prati\AppData\Local\Programs` | `5.070` | Installed local user programs |
| `C:\Users\prati\AppData\Local\Google` | `4.455` | Chrome user profile (`Cache 0.228 GB`, `Code Cache 0.355 GB`, plus extensions/IndexedDB) |
| `C:\Users\prati\AppData\Local\Microsoft` | `3.701` | Edge (`0.684 GB`) + Office/Teams/VS caches |
| `C:\Users\prati\AppData\Local\Packages` | `2.563` | UWP Windows Store app data |
| `C:\Users\prati\AppData\Roaming` | `2.229` | User app configs |
| `C:\Users\prati\AppData\Local\npm-cache` | **`1.204`** | **Safely removable** (`npm cache clean --force`) |
| `C:\Users\prati\.gradle` | **`1.161`** | **Safely removable** Gradle build cache if no active Android build |
| `C:\Users\prati\AppData\Local\uv` | **`1.034`** | **Safely removable** (`uv cache clean`) |
| `C:\Users\prati\.cache` | **`0.762`** | **Safely removable** (`pip`/`huggingface`/tool caches) |
| `C:\Users\prati\AppData\Local\pip` | **`0.695`** | **Safely removable** (`pip cache purge`; CUDA caches already on `D:\TRINETRA\pip_cache`) |
| `C:\Windows\SoftwareDistribution\Download` | **`0.269`** | **Safely removable** via Windows Disk Cleanup (`cleanmgr`) |
| Standalone installers in `C:\Users\prati\` | `0.415` | `Antigravity.exe` (`0.204 GB`), `Postman (x64).exe` (`0.150 GB`), `Git-2.54.0-64-bit.exe` (`0.061 GB`) |

---

## 3. Live Top RAM Consumers (15.71 GB Total, 1.32 GB Available)

| Process | RSS (MB) | Notes |
|---|---:|---|
| `chrome.exe` (5 renderer/browser processes) | `2,376.1` | Closing Chrome recovers `> 2.3 GB` RAM immediately |
| `Antigravity IDE.exe` + `agy.exe` | `1,227.6` | Active IDE session |
| `python.exe` | `593.0` | Measurement process (exited after check) |
| `msedgewebview2.exe` | `492.0` | Embedded webview |
| `pyrefly.exe` | `485.0` | Language server |
| `MsMpEng.exe` | `413.5` | Windows Defender |
| `WhatsApp.Root.exe` | `251.0` | Messaging app — close during training runs |

---

## 4. Safe Manual Cleanup Plan (User-Executed Only)

To satisfy `C: >= 15 GB` free and `RAM >= 4 GB` available without touching personal data or TRINETRA:
1. Run Windows **Disk Cleanup** (clean `Windows Update Cleanup`, `Delivery Optimization`, `Temporary Files`) and clean package caches (`npm cache clean --force`, `uv cache clean`, `pip cache purge`, remove `C:\Users\prati\.cache`): **reclaims ~`3.96 GB`** (`npm-cache + uv + pip + .cache + SoftwareDistribution`).
2. Clean or remove unused `C:\Users\prati\Miniconda3` package cache (`conda clean --all`, or uninstall unused conda envs keeping `D:\TRINETRA\.venv_cuda` and `D:\TRINETRA\TRINETRA-main\.venv`): **reclaims up to `~4–12.5 GB`**.
3. Optionally disable hibernation if not required (`powercfg /h off` in elevated cmd): **reclaims `6.29 GB`** (`C:\hiberfil.sys`) immediately.
4. Review `C:\ProgramData\McAfee` (`17.418 GB` — huge AV/quarantine/update bloat) and standalone installers in `C:\Users\prati\` (`0.415 GB`).
5. Before running full Phase 6.1.3 memmap materialization, close Chrome + WhatsApp + unneeded background apps so physical available RAM exceeds **`4.0 GB`**.
