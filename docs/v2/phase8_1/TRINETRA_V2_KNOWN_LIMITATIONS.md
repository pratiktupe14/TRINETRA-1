# TRINETRA v2.0 — Known Limitations (Phase 8.1)

1. **Physical-Host Remediation Disabled:** Host firewall writes, malware removal, OS SFC/DISM repairs, host isolation, and Level 4 autonomous defence remain locked (`SAFE_MODE=True`, `HOST_DISABLED`, `DESIGN_ONLY_DISABLED`).
2. **External Providers Unconfigured/Unavailable:** `defender_for_endpoint` (`LICENSE_REQUIRED`), `enterprise_nac_provider`, `encrypted_external_repo`, `immutable_cloud_lock` (`UNCONFIGURED`), and external SAST CLIs (`UNAVAILABLE`).
3. **Guest VM Labs Pending:** `OS_REPAIR_LAB_VALIDATION_PENDING`, `REAL_ENDPOINT_ISOLATION_VALIDATION_PENDING`.
4. **Local Backups Are Not Immutable:** Ordinary writable local SHA-256 backups are not ransomware-proof.
5. **GPU Neural H1–H3 Deferred:** Host `C:` free space (`7.37 GB` at Phase 8.1) remains below the `15 GB` RTX 3050 training safety gate.
6. **Simulated Action-WM Scope:** Phase 7.8 paired lab (`+85.27%` vs persistence) uses deterministic simulated transitions, not real-world enterprise causal trials.
