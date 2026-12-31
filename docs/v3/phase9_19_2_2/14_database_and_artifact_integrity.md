# Database & Protected Artifact Integrity

- Canonical SQLite DBs: **`20 / 20` `ok` (`0` FK violations)**
- Extra research/shadow SQLite DBs: **`4 / 4` `ok` (`0` FK violations)**
- External services: `postgresql=UNCONFIGURED`, `redis=UNCONFIGURED`, `pgvector=UNCONFIGURED`, `s3=UNCONFIGURED`.
- **Protected artifacts (post-pytest `task-23044`):** **`9 / 9` MATCH (`PA_OK=True`)** including `artifacts/incidents/cyberheal.db` (`8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72`).
