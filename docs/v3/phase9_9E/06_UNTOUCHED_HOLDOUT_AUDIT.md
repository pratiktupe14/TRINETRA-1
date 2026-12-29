# Untouched Holdout Session Audit

- **Previously exposed CIC-IDS2017 sessions (NOT untouched):** `Monday` (train, `pos=0`), `Tuesday` (validation, `first_pos=1133`), `Wednesday` (previously evaluated in 9.9C/9.9D, `first_pos=654`).
- **Genuinely untouched holdouts evaluated in Phase 9.9E:**
  - `CIC17_Thursday-WorkingHours-Morning-WebAttacks` (`n=17,034`, `pos=2,368`, `first_pos=1262`, subtle WebAttacks).
  - `CIC17_Friday-WorkingHours-Afternoon-DDos` (`n=22,573`, `pos=12,848`, `first_pos=1887`, volumetric DDoS).
- **External cross-dataset holdout:** `CSE-CIC-IDS2018` (`30s` bins, `280-D`).
- **Evaluation integrity:** Zero model weights were updated or tuned on any holdout session.
