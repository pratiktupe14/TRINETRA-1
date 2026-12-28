# TRINETRA v3.0 — Isolated Laboratory Plan

- **Current Working Tier (Level 2):** Disposable `127.0.0.1` loopback HTTP peers, temporary code/config repair fixtures, and isolated SHA-256 backup/restore directories. Requires no VM hardware.
- **Planned Tier (Level 3 — Currently Blocked):** Guest Windows/Linux VMs on host-only virtual networks with snapshot/revert before and after every experiment (blocked until firmware virtualization is enabled manually by the operator and VM software is installed).
- **Hard Boundary:** Zero live malware execution, zero physical-host firewall/AV/OS mutations, zero unauthorized external scanning.
