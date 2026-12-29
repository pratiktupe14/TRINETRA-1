# Guardian Default-Deny Policy Engine

Evaluates environment, resource gate, plan expiration, allowlist, fixture registration, `plan_hash` integrity, conflicting evidence, evidence sufficiency, uncertainty (`>0.35`), and approval requirement. Physical-host actions always return `BLOCKED_BY_ENVIRONMENT`.
