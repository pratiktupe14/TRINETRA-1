# TRINETRA v1.0 — Local Installation, Deployment & Security Operations Guide

**Deployment Scope:** **Local Offline Research & SIH Demonstration Only** (`127.0.0.1`, `SAFE_MODE=True`)  
**Verified OS / Runtime:** Windows 11, Python `3.10–3.12` (`.venv`), Node.js / Vite `6`, Optional Npcap `1.90`

---

## 1. System Prerequisites & Dependency Inventory

### Python Backend (`requirements.txt` + `.venv`)
Core verified dependencies: `fastapi`, `uvicorn[standard]`, `pydantic`, `torch`, `numpy`, `scipy`, `scikit-learn`, `joblib`, `pandas`, `scapy`, `psutil`, `loguru`, `pytest`, `httpx`, `matplotlib`.
- `pip check` status: exit code `0` (`No broken requirements found`).
- *Isolation Rule:* Keep operational runtime `D:\TRINETRA\TRINETRA-main\.venv` separate from GPU research training `D:\TRINETRA\.venv_cuda`.

### Frontend (`package.json`)
`react` `18`, `vite` `6`, `tailwindcss`, `lucide-react`, `recharts` (built offline into `dist/` via `npm run build`).

---

## 2. Step-by-Step Windows Installation & Verification

```powershell
# 1. Clone / open workspace
cd D:\TRINETRA\TRINETRA-main

# 2. Verify Python & npm dependencies (if fresh environment)
.venv\Scripts\python.exe -m pip check
npm install
npm run build

# 3. Copy environment template (optional customizations)
copy .env.example .env

# 4. Run mandatory preflight check (exit 0 required)
START_TRINETRA.bat -CheckOnly
```

---

## 3. Startup, Operator Authentication & Shutdown

1. **Launch Console & Backend (`127.0.0.1`):**
   ```bat
   START_TRINETRA.bat
   ```
   Starts Uvicorn backend on `http://127.0.0.1:8000` and Vite UI on `http://127.0.0.1:5173`. Custom ports are supported (`START_TRINETRA.bat -ApiPort 8015 -UiPort 5175`).
2. **Operator Token Session:**
   - Local operator token auto-provisions on first startup at `artifacts/runtime_logs/.trinetra_operator_token` (or override via `TRINETRA_LOCAL_AUTH_TOKEN`).
   - Enter the token in the React Console Settings / Auth Modal to unlock `24` sensitive mutation routes and WebSocket (`ws_ticket`) telemetry.
   - `GET /api/v1/monitor/status`, `/api/v1/health`, and readonly GET dashboards remain accessible locally on `127.0.0.1`.
3. **Graceful Shutdown & Audit Check:**
   ```bat
   STOP_TRINETRA.bat
   ```
   Stops both services cleanly and queries `cyberheal.db` for any remaining in-flight pipeline states (`INVESTIGATING`, `DIAGNOSED`, `RESPONSE_PLANNED`, `GUARDIAN_REVIEW`, `SIMULATION_RUNNING`, `REMEDIATING`, `VERIFYING`, `ROLLBACK_PENDING`) plus SHA-256 `audit_events` chain integrity.

---

## 4. Portable Environment Variables & Configuration

| Variable | Purpose | Default / Safe Value |
|---|---|---|
| `SAFE_MODE` / `CYBERHEAL_SAFE_MODE` | Hard safety interlock prohibiting host OS mutations | `true` (mandatory) |
| `TRINETRA_LOCAL_AUTH_TOKEN` | Explicit operator token for sensitive API mutations | Auto-generated local secret file |
| `TRINETRA_DB_PATH` | Override SQLite persistence file (used by tests/demos) | `artifacts/incidents/cyberheal.db` |
| `TRINETRA_CICIDS2017_ZIP` | Portable path to CIC-IDS2017 zip corpus | Configurable via `.env` |
| `TRINETRA_CICIDS2018_DIR` | Portable path to CSE-CIC-IDS2018 CSV folder | Configurable via `.env` |
| `TRINETRA_CTU13_DIR` | Portable path to CTU-13 `.binetflow` root directory | Enables CTU-13 pytest benchmarks |
| `TRINETRA_ENABLE_WINDOWS_EVENTLOG` | Optional privileged Windows EventLog daemon | `false` (disabled in offline mode) |

---

## 5. Security Policy & Responsible Disclosure

- **Localhost Trust Boundary:** Backend binds strictly to `127.0.0.1` (`SecurityBoundaryMiddleware`), enforces CSPRNG single-use 30s WebSocket tickets, strips secrets from Vite bundles, sandboxes `/api/v1/dashboard/reports/download` against `.trinetra_operator_token`/`.db`/`.pt` exfiltration, and validates inputs against command injection & broad CIDRs.
- **Not Certified For Unsupervised Enterprise Production Blocking:** Keep `SAFE_MODE=True`; never expose ports `8000` or `5173` directly to untrusted WAN interfaces without TLS reverse-proxy + multi-tenant OIDC/RBAC.
- **Dataset Licensing:** CIC-IDS2017, CSE-CIC-IDS2018 (UNB/CIC), and CTU-13 (Stratosphere IPS) remain subject to their respective academic licenses and are not redistributed inside repository source.
