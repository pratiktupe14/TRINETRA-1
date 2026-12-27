# TRINETRA v2.0 — Installation & Local Run Guide

## Prerequisites

- **OS:** Windows 10/11 (primary tested host; read-only Windows collectors and optional Npcap `1.90`)
- **Python:** `3.10–3.12` (CPU runtime venv `.venv`; optional isolated CUDA venv `.venv_cuda` for GPU research)
- **Node.js:** `18+` with `npm`
- **Hardware (tested baseline):** Intel Core i5-12450HX, `16 GB` RAM, NVIDIA RTX 3050 6 GB Laptop GPU (optional for CPU runtime)

## 1. Clone and Checkout

```powershell
git clone https://github.com/pratiktupe14/TRINETRA-1.git
cd TRINETRA-1
```

## 2. Backend Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 3. Frontend Dependencies & Production Build

The Vite React frontend lives at the repository root:

```powershell
npm install
npm run build
```

## 4. Environment Configuration

Copy `.env.example` (if present) or set local environment variables without committing secrets:

- `SAFE_MODE=True` (enforced by default; do not disable)
- `TRINETRA_LOCAL_AUTH_TOKEN=<strong-local-token>` (required for mutating API routes)
- `TRINETRA_CTU13_DIR=<path-to-ctu13>` (optional; enables CTU-13 benchmark tests)

## 5. Preflight & Launch

```powershell
.\START_TRINETRA.bat -CheckOnly
```

Verify ports `8000` (FastAPI) and `5173` (Vite) are free, then run `.\START_TRINETRA.bat`.

## 6. Isolated Test Execution

Always run `pytest` against isolated temporary databases via `src/shield_rca/v2/protected_guard.py::build_isolated_test_env()` so operational SQLite records are never touched.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```
