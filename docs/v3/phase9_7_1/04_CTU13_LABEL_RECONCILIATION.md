# 04 — CTU-13 Scientific Label Reconciliation

- **File:** `capture20110810.binetflow` (`386,629,271` bytes)
- **Full streaming row count:** **`2,824,636`** (`2011/08/10 09:46:59.607825` → `2011/08/10 15:54:07.368340`)
- **Full label counts:** `NORMAL = 30,387` | `BACKGROUND = 2,753,288` (`97.47%` — **NOT** verified benign!) | `BOTNET = 40,961` | `UNKNOWN = 0`
- **Botnet onset:** Row **`675,613`** (`2011/08/10 11:04:24.863449`), last row `2,785,439`.
- **Phase 9.7 20k slice reconciliation:** `14,000` train (`0..13999`) + **`2` purged (`14000..14001`)** + `3,000` val (`14002..17001`) + **`2` purged (`17002..17003`)** + `2,996` test (`17004..19999`) = **`20,000` exact**. Label counts in `[0:20000]`: `NORMAL=206`, `BACKGROUND=19,794`, **`BOTNET=0`** (proving single-class `INSUFFICIENT_GROUND_TRUTH`).
- **Representative onset 30k window (`[670000:700000]`):** `2011/08/10 11:03:34.156727` → `2011/08/10 11:07:47.162905` — `NORMAL=256`, `BACKGROUND=29686`, `BOTNET=58`, `UNKNOWN=0`.
- **Scenario-isolated 65-D benchmark used in Phase 9.7.1:** `CTU13_scenario_3[0:2500]` (train, `pos=26/2500` disclosed) → `CTU13_scenario_1` (val, `pos=570/735`) → `CTU13_scenario_2` (test, `pos=406/504`).
