# 24-State Workflow State Machine

Explicit `ALLOWED_WF_TRANSITIONS` across all 24 states (`CREATED` through `COMPLETED`/`REJECTED`/`ESCALATED`/`FAILED`/`CANCELLED`/`EXPIRED`) with optimistic concurrency (`expected_version`) and pause/resume guards.
