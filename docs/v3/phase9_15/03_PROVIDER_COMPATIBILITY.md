# Provider Compatibility Matrix

| Provider | Category | Availability | Auth | Enabled | Reason |
| --- | --- | --- | --- | --- | --- |
| Microsoft Defender Antivirus | `ANTIVIRUS` | `READ_ONLY` | `READ_ONLY` | `DISABLED` | Read-only telemetry adapter; remediation & policy edits disabled. |
| Windows Firewall | `FIREWALL` | `READ_ONLY` | `READ_ONLY` | `DISABLED` | Virtual policy simulation only; physical firewall modifications disabled. |
| Windows Security Center | `POSTURE` | `READ_ONLY` | `INSUFFICIENT_PERMISSIONS` | `DISABLED` | WSC elevation never requested automatically. |
| Linux Security Posture | `POSTURE` | `UNSUPPORTED_PLATFORM` | `UNSUPPORTED_PLATFORM` | `DISABLED` | Current host is Windows; Linux posture NOT validated on real host. |
| TRINETRA YARA Engine (Phase 9.3.1) | `DETECTION` | `AVAILABLE` | `AUTHORIZED` | `READ_ONLY` | Reuses existing yara_engine on benign fixture markers only. |
| TRINETRA Sigma Engine (Phase 9.3.1) | `DETECTION` | `AVAILABLE` | `AUTHORIZED` | `READ_ONLY` | Reuses existing sigma_engine for offline replay metadata only. |
| Enterprise EDR Integration | `EDR` | `UNCONFIGURED` | `UNCONFIGURED` | `DISABLED` | No enterprise EDR provider configured; never fabricated. |
