# False-Negative Root Cause Analysis (6 Missed Synthetic Events)

Under the strict recursive-descent evaluator, 6 of 8 synthetic positive events missed within the bounded 160-rule subset:

1. **Missing telemetry / schema mismatch (`INSUFFICIENT_FIELDS` = 131 pairs):** Many real SigmaHQ rules require Sysmon-specific fields (`OriginalFileName`, `Hashes`, `IntegrityLevel`, `TargetImage`, `CommandLine` variants) not populated in minimal fixtures.
2. **Unsupported semantics (`UNSUPPORTED` = 153 pairs):** Rules using keyword/list detections or non-boolean modifiers were explicitly marked `UNSUPPORTED` instead of loosely simplified.
3. **Rule selection cap / product filter (`NOT_EVALUATED` = 648 pairs):** Evaluating only 160 prioritized `process_creation` rules excluded rules outside that window (e.g., Linux reverse-shell or registry-run rules requiring `registry_set`).
4. **Evaluator false-positive bug fixed:** Previously, `"Suspicious Child Process of Notepad++ Updater - GUP.Exe"` falsely hit 3 events due to loose filter handling; fixing it removed spurious matches and made Recall (`0.25`) strictly honest rather than inflated by accidental hits.
