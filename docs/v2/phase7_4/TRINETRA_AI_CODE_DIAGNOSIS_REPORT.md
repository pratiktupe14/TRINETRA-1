# TRINETRA v2.0 — AI Code Diagnosis Report (Phase 7.4)

- **Provider:** `deterministic_local_analyzer` (`diagnose_finding()` in `repair.py`)
- **Output Fields:** `finding_id`, `root_cause`, `impact`, `strategy`, `uncertainty_note`, `provider`
- **Safety:** Never executes untrusted repository code and explicitly flags uncertainty and ignores untrusted code comments.
- **Limitation:** External LLM-assisted diagnosis is disabled in offline `SAFE_MODE=True` to guarantee zero source-code exfiltration.
