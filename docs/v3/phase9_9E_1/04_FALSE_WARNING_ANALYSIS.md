# Exact Breakdown of the Reported 55 Unmatched Warnings (`Fri-DDos`, `tol=30`)

```json
{
  "matched_pre_onset": 1,
  "matched_during_attack": 1,
  "unmatched_inside_attack_duplicate": 194,
  "unmatched_benign_in_pre_window_duplicate": 3,
  "unmatched_benign_outside_pre_window": 52
}
```

- `matched_pre_onset` (`1`) + `matched_during_attack` (`1`) + `unmatched_inside_attack_duplicate` (`194`) + `unmatched_benign_in_pre_window_duplicate` (`3`) + `unmatched_benign_outside_pre_window` (`52`) = **`251` total deduplicated warnings**.
- `52 + 3 = 55` unmatched benign warnings (**`18.44` false warnings per `1,000` windows**).
- Note why step-level precision (`0.8872` in 9.9E) looked high while warning-level pre-onset precision was `0.004` (`1/251`): the 993-step volumetric attack region dominates window-level positive counts.
