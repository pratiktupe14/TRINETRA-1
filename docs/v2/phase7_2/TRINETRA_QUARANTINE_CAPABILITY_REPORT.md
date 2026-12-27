# TRINETRA Phase 7.2 — Quarantine Capability Report
- Provider-managed abstraction only (`QuarantineRecord`); zero arbitrary file moving/deletion substitutes.
- **Microsoft Defender (`PHYSICAL_HOST_READ_ONLY`):** `quarantine_capability = UNSUPPORTED`, `remediation_capability = UNSUPPORTED`, `restore_capability = UNSUPPORTED` under `SAFE_MODE=True`.
- **Simulated Lab AV (`SIMULATION`):** Full simulated quarantine, verification, fault injection, and restore eligibility verified.
