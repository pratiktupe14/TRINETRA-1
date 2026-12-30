# Enterprise Identity Provider Matrix

| Provider | Connector | Config | Live | Reason |
| --- | --- | --- | --- | --- |
| Microsoft Active Directory | `UNCONFIGURED` | `UNCONFIGURED` | `False` | Live directory connection strictly disabled; offline sanitized export only. |
| Microsoft Entra ID | `UNCONFIGURED` | `UNCONFIGURED` | `False` | No Entra tenant configured; never fabricated. |
| LDAP-Compatible Directory | `UNCONFIGURED` | `UNCONFIGURED` | `False` | Live LDAP binds disabled. |
| Windows Local Account Metadata | `READ_ONLY` | `EXPORT_ONLY` | `False` | No real account enumeration or mutations executed. |
| Linux Account Metadata | `UNSUPPORTED_PLATFORM` | `EXPORT_ONLY` | `False` | Current host is Windows; Linux offline LogHub metadata only. |
| Google Workspace Export Metadata | `EXPORT_ONLY` | `UNCONFIGURED` | `False` | Sanitized offline export contract only. |
| Generic Sanitized CSV/JSON Fixture Import | `AUTHORIZED` | `SIMULATED` | `False` | Self-authored disposable synthetic fixtures only. |
