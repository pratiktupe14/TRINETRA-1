# Phase 9.19.7 — 37 Reproducibility Guide

1. Branch: `develop-v3` (`SAFE_MODE=True`).
2. Regression: `pytest -q --tb=short` (with `.venv`).
3. Launcher check: `START_TRINETRA.bat -CheckOnly`.
4. Packaged release staging: `D:\TRINETRA\releases\v3\phase9_19_7\` (verify against `SHA256SUMS.txt` and `33_RELEASE_SHA256_MANIFEST.json`).
5. Never run against operational `cyberheal.db`; always pass isolated `TRINETRA_DATA_ROOT`.
