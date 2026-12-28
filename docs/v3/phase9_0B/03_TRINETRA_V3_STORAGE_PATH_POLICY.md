# TRINETRA v3.0 — Storage Path Policy

`V3PathManager` enforces normalization, approved-root checks, traversal rejection, symlink/Windows junction rejection, read-only `dataset`/`backup` roots, and protected artifact write refusal (reusing `v2.protected_guard`).
