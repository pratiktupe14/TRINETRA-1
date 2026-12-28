# 19 — Remediation Advisory Design
`remediation_advisory.py` generates source-backed advisory-only plans referencing only source-declared fixed versions and CISA KEV required actions. Always sets `advisory_only=True`, `automatic_patching_enabled=False`, `human_review_required=True`. Never modifies repos or executes OS repair commands.
