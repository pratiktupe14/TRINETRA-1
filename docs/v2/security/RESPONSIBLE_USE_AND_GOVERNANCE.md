# TRINETRA v2.0 — Security, Governance & Responsible Use

## Core Safety Posture

- **`SAFE_MODE=True`** is strictly enforced across backend, Guardian, and frontend.
- **Physical-host remediation is disabled (`HOST_DISABLED`):** no real firewall edits, no physical-host malware removal, no OS SFC/DISM repairs, and no host network isolation.
- **Level 4 autonomous defence is locked (`DESIGN_ONLY_DISABLED`).**
- **Human-in-the-loop authorization:** Guardian Safety Engine `v4.2.0` (`19` deterministic checks) and SHA-256 `plan_hash` approval CAS gate every response execution in simulation or disposable fixture labs.

## Responsible Use Boundaries

1. Run passive network capture (`Npcap`/`Scapy`) **only** on interfaces and networks you own or are explicitly authorized to monitor.
2. Never deploy experimental research models (`0/25` promoted) to drive real-world defensive blocking.
3. Do not treat local SHA-256 backups as immutable or ransomware-proof storage.
4. Keep tokens, `.env` files, raw datasets, PCAPs, SQLite operational databases, and local model checkpoints out of Git commits.

## Known Security & Tooling Findings (Phase 8.1)

| ID | Severity | Summary | Status |
|---|---|---|---|
| SEC-001 | LOW | Historical `cyberheal.db` approval-expiry update during unisolated Phase 7.4 Playwright poll | RESOLVED (`build_isolated_test_env()` enforced) |
| SEC-002 | MEDIUM | External CLIs (`bandit`, `semgrep`, `gitleaks`, `pip-audit`) not installed in host | OPEN_DOCUMENTED (built-in AST SAST & secret redactor active) |
| SEC-003 | MEDIUM | Writable local backups are not immutable | OPEN_DOCUMENTED |
| SEC-004 | LOW | `42` benign `sklearn` Ridge conditioning warnings in benchmark test | OPEN_INFORMATIONAL |
| SEC-005 | INFO | Physical-host remediation & Level 4 autonomy disabled by design | ACCEPTED_BY_DESIGN |
