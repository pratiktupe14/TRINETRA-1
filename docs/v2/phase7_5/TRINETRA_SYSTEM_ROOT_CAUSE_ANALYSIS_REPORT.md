# TRINETRA v2.0 — System Root-Cause Analysis Report (Phase 7.5)

- **Provider:** `deterministic_local_rca` (`deterministic_root_cause_analysis()`).
- **Output:** Structured `RootCauseRecord` separating plausible hypotheses (`is_verified_root_cause = false`) from verified causes, including `alternative_hypotheses`, `evidence_confidence`, `missing_evidence`, and `recommended_diagnostics`.
- **Prompt-Injection Safety:** Untrusted log/config text cannot authorize commands or bypass Guardian.
