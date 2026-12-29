# 08 — Phase 9.8 Correlation False-Positive Investigation

Baseline controlled fixture: `TP=6`, `FP=3`, `FN=0` (`Precision=0.6667`, `Recall=1.0`, `F1=0.8000`).

Exact 3 false-positive edges identified:
- `auth_1` (`IDENTITY/OBSERVED`) ↔ `det_1` (`DETECTION/DERIVED`), `delta_sec=60.0s`, `conf=0.92`
- `ai_1` (`AI_ANOMALY/PREDICTED`) ↔ `sys_1` (`SYSTEM_HEALTH/OBSERVED`), `delta_sec=5.0s`, `conf=0.835`
- `det_1` (`DETECTION/DERIVED`) ↔ `auth_2` (`IDENTITY/OBSERVED`), `delta_sec=60.0s`, `conf=0.92`

**Root causes (honest — zero fake accuracy changes):**
1. **`auth_1/auth_2` ↔ `det_1`:** Shared host & 5m window caused `DERIVED` outbound-flow detection alert to correlate with unrelated `IDENTITY` auth bursts (needs semantic domain/event-type compatibility guard).
2. **`ai_1` (`PREDICTED`, `MEDIUM`) ↔ `sys_1` (`HEALTHY`):** Conflict detector only checked `HIGH`/`CRITICAL` against `HEALTHY`, letting a `MEDIUM` `PREDICTED` AI score emit `CORRELATED`.
