# 03 — Dataset Inventory & Representativeness

Verified read-only on `D:\TRINETRA\dataset`, `D:\TRINETRA\file`, and `D:\TRINETRA\phase6_2_materialized`.

| Dataset | Location | Size / Rows | Labels / Status |
|---|---|---|---|
| `CIC-IDS2017` (materialized 280-D) | `D:\TRINETRA\phase6_2_materialized\stage_a_cic2017_280d` | `283,052 × 280`, 8 sessions | `0`: `200,656`, `1`: `82,396`; `0` non-monotonic sessions |
| `CIC-IDS2017` (raw ZIP) | `D:\TRINETRA\file\archive.zip` | `240.84 MB`, 8 CSV entries | Verified read-only via `ZipFile` (not extracted) |
| `CSE-CIC-IDS2018` (materialized 30s 280-D) | `D:\TRINETRA\phase6_2_materialized\stage_b_cse2018_30sbins_280d` | `10,569 × 280`, 10 sessions | `0`: `8,095`, `1`: `2,474` |
| `CTU-13` (materialized 30s 65-D) | `D:\TRINETRA\phase6_2_materialized\stage_c_ctu13_65d` | `15,802 × 65`, 13 scenarios | `0`: `8,776`, `1`: `7,026` |
| `CTU-13 S1` (raw `.binetflow`) | `D:\TRINETRA\dataset\01_network_security\ctu13\CTU-13-Dataset\1\capture20110810.binetflow` | `386.63 MB`, `2,824,636` rows | `NORMAL=30,387`, `BACKGROUND=2,753,288`, `BOTNET=40,961`, `UNKNOWN=0` |
| `CTU-13` (full ZIP) | `D:\TRINETRA\file\CTU13.zip` | `2.53 GB`, 55 entries | All 13 scenarios confirmed read-only |
| `CICIoT2023` / `Edge-IIoTset` | `D:\TRINETRA\dataset\01_network_security\` | `97.5 MB` / `27.27 MB` (`.rar`) | `PREPROCESSED_SUBSET` only |
| `LANL` | `D:\TRINETRA\dataset\02_identity_security\lanl\` | `10,732.37 MB` (5 `.gz`) | Auth/flows/DNS/processes/redteam |
| `LogHub` & `AIOps 2020` | `D:\TRINETRA\dataset\03_system_intelligence\` | 8 LogHub sets + `2.94 GB` AIOps ZIP | Raw/2k logs verified |
