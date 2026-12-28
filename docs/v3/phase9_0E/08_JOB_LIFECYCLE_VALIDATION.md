# 08 — Job Lifecycle Validation Report

**11 Explicit States:** `CREATED`, `QUEUED`, `RUNNING`, `PAUSE_REQUESTED`, `PAUSED`, `CANCEL_REQUESTED`, `CANCELLED`, `VALIDATING`, `COMPLETED`, `FAILED`, `RESOURCE_BLOCKED`.

- **Experiment F (`COMPLETED`):** PASS — atomic claim, checkpoint save, Parquet commit, independent SHA-256 verification, lineage row recorded.
- **Experiment G (`PAUSE_REQUESTED -> PAUSED -> QUEUED -> COMPLETED`):** PASS — cooperative pause at batch checkpoint & clean resume to completion.
- **Experiment H (`CANCEL_REQUESTED -> CANCELLED`):** PASS — stopped cleanly, released worker ownership, removed job-owned `.tmp` artifact.
- **Invalid Transition Guard:** Verified `COMPLETED -> RUNNING` raises `InvalidJobTransitionError` and `QUEUED -> COMPLETED` via API returns `HTTP 400`.
