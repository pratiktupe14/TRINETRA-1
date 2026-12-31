# Modular Package Architecture

| Edition | Contents | Redistribution Rule |
| --- | --- | --- |
| **TRINETRA Core** | Desktop shell, FastAPI, React `dist/`, SQLite/DuckDB/Viewer, empty DB init | Excludes raw datasets, `cyberheal.db`, CUDA, `scapy`, `psycopg` |
| **TRINETRA AI Pack** | Approved CPU model artifacts + SHA-256 manifests | Optional; absent models report `MODEL_UNAVAILABLE` |
| **TRINETRA Research Pack** | Experiment scripts, evaluation harnesses, docs | Developer/researcher opt-in; no raw dataset redistribution |
| **TRINETRA GPU Pack** | Separate CUDA PyTorch runtime (`.venv_cuda`) | Opt-in only for NVIDIA systems; Core works CPU-only |
