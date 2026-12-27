# Security Policy — TRINETRA v2.0 (Research Release Candidate)

## Operational Safety Posture

TRINETRA v2.0 (`develop`, preparing `v2.0.0-rc.1`) is an **offline cybersecurity research and governed self-healing laboratory platform**, not an unsupervised enterprise production firewall or autonomous host-remediation agent.

- **`SAFE_MODE=True` is mandatory.** Level 4 physical-host autonomous defence is strictly **`DESIGN_ONLY_DISABLED`**.
- **Protected artifact write guard (`src/shield_rca/v2/protected_guard.py`).** Test and Playwright harnesses strictly isolate all SQLite stores under `D:\TRINETRA\tmp\` via `build_isolated_test_env()` and block writes targeting protected ML checkpoints, scalers, `cyberheal.db`, and operator tokens.
- **Experimental model isolation.** All `25` research models (`Candidates C, D, E, F, G` and statistical baselines) remain `UNPROMOTED_RESEARCH / SHADOW_ONLY` and are blocked from authorizing containment actions by `GuardianSafetyEngine` (`Policy v4.2.0`).
- **Zero outbound telemetry by default.** `TRINETRA_OFFLINE_ONLY=true`; `ThreatIntelAgent` uses local offline stores only.

## Local Authentication & Trust Boundary

- FastAPI binds to **`127.0.0.1`** by default with `SecurityBoundaryMiddleware` and strict localhost CORS origins.
- **`24` sensitive operational mutation routes** enforce mandatory local operator token authentication (`X-TRINETRA-Token` or `Authorization: Bearer`) returning `HTTP 401` when unauthenticated.
- WebSocket connections (`/api/v1/monitor/ws`) require single-use 30-second CSPRNG tickets issued via `POST /api/v1/auth/operator-verify`.
- `GET /api/v1/dashboard/reports/download` rejects `artifacts/runtime_logs/`, secret dotfiles (`.trinetra_operator_token`), SQLite databases (`.db`), binary checkpoints (`.pt`, `.joblib`), and `../` traversal, permitting only `.json`, `.csv`, `.md`, `.txt`, `.pdf`, `.yaml`, and `.yml` report formats.
- Human approvals bind a canonical SHA-256 `proposal_hash` with atomic SQLite CAS; expired or revoked approvals return `HTTP 410`.

## Excluded Sensitive & Binary Assets

The public repository intentionally excludes:
- `.env` files, API keys, credentials, and `.trinetra_operator_token`
- Operational SQLite databases (`artifacts/incidents/*.db*`), backups, runtime logs, and local traces
- Raw datasets (`CIC-IDS2017`, `CSE-CIC-IDS2018`, `CTU-13`), PCAP/PCAPNG captures, archives, and memory-mapped tensors
- Trained model weights and scalers (`*.pt`, `*.pth`, `*.joblib`, `*.pkl`) pending independent redistribution and size review

## Reporting a Vulnerability

Do **not** open a public issue containing credentials, tokens, packet captures, or exploit payloads against live infrastructure.

Please report suspected vulnerabilities privately to the repository maintainer via GitHub security advisories or profile contact:
- Maintainer: **Pratik Dilip Tupe** — https://github.com/pratiktupe14

Include reproduction steps inside an isolated local environment (`SAFE_MODE=True`), affected file path/endpoint, and observed vs. expected behavior.
