# Privacy & Safety Controls

- Namespace-scoped pseudonymization prevents cross-tenant identity merging (`IG06`).
- `is_credential_field_name` strips passwords/MFA codes/tokens on import (`IG04`).
- `REGISTRATION` alone never implies `ENFORCED` MFA (`IG16`).
- `SESSION_RECONSTRUCTION_UNSUPPORTED` returned honestly when session evidence absent (`IG36`).
- `ACCOUNT_MUTATION_ENABLED=False` cannot be overridden by Guardian approval (`IG56`, `IG57`).
