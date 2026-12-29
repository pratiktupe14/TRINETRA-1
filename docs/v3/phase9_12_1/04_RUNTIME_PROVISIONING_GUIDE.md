# Isolated Future Runtime Provisioning Guide

| Runtime | Current Status | Future Isolated Provisioning |
| --- | --- | --- |
| Python | `AVAILABLE` | Already installed in project .venv |
| Node.js | `AVAILABLE` | Already installed on host PATH |
| FastAPI | `AVAILABLE` | Already installed in project .venv |
| Flask | `DEPENDENCY_MISSING` | Future isolated venv: pip install flask (not installed in Phase 9.12.1) |
| Django | `DEPENDENCY_MISSING` | Future isolated venv: pip install django (not installed in Phase 9.12.1) |
| Express.js | `DEPENDENCY_MISSING` | Future isolated folder: npm install express |
| Next.js | `DEPENDENCY_MISSING` | Future isolated folder: npm install next react react-dom |
| React | `AVAILABLE` | Already installed in repository package.json |
| SQLite | `AVAILABLE` | Built into Python stdlib |
| PostgreSQL | `POSTGRESQL_UNCONFIGURED` | Future isolated lab container/instance (POSTGRESQL_UNCONFIGURED today) |
| Redis | `DEPENDENCY_MISSING` | Future isolated lab container (no privileged install in this phase) |
| Docker | `DEPENDENCY_MISSING` | Future isolated Docker Desktop / Engine setup |
| Nginx | `DEPENDENCY_MISSING` | Future isolated container or portable binary |
