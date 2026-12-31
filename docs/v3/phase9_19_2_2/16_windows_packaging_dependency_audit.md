# Windows Packaging Dependency Audit (Read-Only)

- Python packages installed (`.venv`): **`129`** (`1385.17 MB`)
- Node deps (`package.json`): **`6`** runtime, **`7`** dev (`dist/`: **`1.44 MB`**)
- Component footprint (excl. raw datasets & optional `.venv_cuda`):
  - `src/`: `10.65 MB`
  - `configs/`: `1.5 MB`
  - `dist/`: `1.44 MB`
  - `artifacts/world_model/`: `102.99 MB`
  - `artifacts/incidents/`: `5.82 MB`
  - `.venv/` (CPU): `1385.17 MB`
  - **Estimated portable bundle total:** **`~1.51 GB`** (datasets excluded; must NOT be redistributed).
- Optional CUDA runtime (`.venv_cuda`): keep separate opt-in module.
- Runtime writable dirs needed: `%LOCALAPPDATA%\TRINETRA\data`, `logs`, `exports`, `backups`.
