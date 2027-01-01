# Phase 9.19.6 — 19 Neural Inference Report

- `63/63` neural `.pt` checkpoints safely deserialized with `torch.load(..., map_location="cpu", weights_only=True)`.
- `58/63` neural checkpoints passed real deterministic CPU forward passes (`18` `WM_N1..N6`, `3` TCN ablations, `18` `AC_N1..N6`, `18` `M5..M10`, `1` `StateResidualDynamicsModel`).
- `5/63` historical candidates (`phase2_3`, `D1`–`D4`) remain `LOAD_ONLY_HISTORICAL_CANDIDATE` (frozen unpromoted checkpoints; architecture classes kept read-only without guessing missing configs).
- Full per-model `L0–L9` breakdown: `docs/v3/phase9_19_6/18_MODEL_VALIDATION_LEVELS.csv`.
