# Advisory Decision Support Ranking (`F05` Example)

| Action | Score | Status | Guardian | Explanation |
| --- | --- | --- | --- | --- |
| RESTORE_FIXTURE_BACKUP | 0.5545 | RECOMMENDED_FOR_REVIEW | True | Advisory score 0.5545 (weights acwm-rank-v1.0); Guardian approval mandatory. |
| VERIFY_INTEGRITY | 0.2605 | ALTERNATIVE_FOR_REVIEW | True | Advisory score 0.2605 (weights acwm-rank-v1.0); Guardian approval mandatory. |
| NO_ACTION | 0.25 | ALTERNATIVE_FOR_REVIEW | True | Advisory score 0.2500 (weights acwm-rank-v1.0); Guardian approval mandatory. |
| DROP_PRODUCTION_DB | None | UNSUPPORTED_ACTION | True | Action 'DROP_PRODUCTION_DB' rejected (not in controlled registry). |
