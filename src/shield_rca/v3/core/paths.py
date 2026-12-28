"""Safe, approved-root storage path management for TRINETRA v3.0 (Phase 9.0B).

Enforces normalization, traversal rejection, symlink / Windows junction rejection,
read-only dataset root defaults, and protected-artifact write prevention.
"""

from __future__ import annotations

import os
import shutil
import stat
from pathlib import Path
from typing import Any

from shield_rca.v2.protected_guard import (
    PROJECT_ROOT,
    is_protected_artifact_path,
)
from shield_rca.v3.core.config import V3Config
from shield_rca.v3.core.exceptions import V3PathSecurityError, V3ProtectedPathError

FILE_ATTRIBUTE_REPARSE_POINT = 0x0400

_EXTRA_PROTECTED_SUBSTRINGS = (
    ".git",
    ".trinetra_operator_token",
    ".env",
    "TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json",
)


def is_reparse_or_symlink(path: Path) -> bool:
    """Detect symlinks and Windows junctions/reparse points without following them."""
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    attrs = getattr(st, "st_file_attributes", 0)
    return bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)


def _check_no_reparse_ancestors(target: Path, root: Path) -> None:
    """Ensure neither target nor any intermediate segment below root is a symlink/junction."""
    cur = root
    try:
        rel_parts = target.relative_to(root).parts
    except ValueError:
        return
    for part in rel_parts:
        cur = cur / part
        if cur.exists() or is_reparse_or_symlink(cur):
            if is_reparse_or_symlink(cur):
                raise V3PathSecurityError(f"Symlink or junction refused: {cur.name}")


def _is_extra_protected(resolved: Path) -> bool:
    parts = {p.lower() for p in resolved.parts}
    if ".git" in parts:
        return True
    name_low = resolved.name.lower()
    if name_low == ".env" or name_low.startswith(".env."):
        if name_low != ".env.v3.example":
            return True
    for tok in _EXTRA_PROTECTED_SUBSTRINGS:
        if tok != ".git" and tok != ".env" and tok.lower() in str(resolved).lower():
            return True
    return False


class V3PathManager:
    """Validated path resolver for approved TRINETRA v3 storage roots."""

    def __init__(self, config: V3Config, project_root: Path | None = None):
        self.config = config
        self.project_root = (project_root or PROJECT_ROOT).resolve()

    def approved_roots(self) -> dict[str, Path]:
        mapping: dict[str, Path | None] = {
            "dataset": self.config.dataset_root,
            "v3_data": self.config.v3_data_root,
            "backup": self.config.backup_root,
            "lab": self.config.lab_root,
            "research": self.config.research_root,
            "logs": self.config.log_root,
            "cache": self.config.cache_root,
            "temp": self.config.temp_root,
        }
        return {k: v.resolve() for k, v in mapping.items() if v is not None}

    def resolve_under_root(
        self,
        root_key: str,
        relative: str | Path,
        *,
        for_write: bool = False,
        must_not_exist: bool = False,
    ) -> Path:
        roots = self.approved_roots()
        if root_key not in roots:
            raise V3PathSecurityError(f"Storage root {root_key!r} is not configured.")
        root = roots[root_key]

        rel = Path(relative)
        if rel.is_absolute() or ".." in rel.parts:
            raise V3PathSecurityError(f"Absolute or traversal path refused under {root_key!r}: {relative!r}")

        candidate_raw = root / rel
        _check_no_reparse_ancestors(candidate_raw, root)
        resolved = candidate_raw.resolve()

        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise V3PathSecurityError(f"Path escapes approved root {root_key!r}.") from exc

        if for_write:
            if root_key in {"dataset", "backup"}:
                raise V3ProtectedPathError(f"Write access refused to read-only root {root_key!r}.")
            if is_protected_artifact_path(resolved, root=self.project_root) or _is_extra_protected(resolved):
                raise V3ProtectedPathError(f"Write access refused to protected artifact: {resolved.name}")
            if must_not_exist and resolved.exists():
                raise V3PathSecurityError(f"Refusing to overwrite existing output path: {resolved.name}")

        return resolved

    def ensure_writable_dir(self, root_key: str, relative: str | Path = "") -> Path:
        """Explicitly create a writable subdirectory (never called automatically on import/startup)."""
        if root_key in {"dataset", "backup"}:
            raise V3ProtectedPathError(f"Refusing directory creation inside read-only root {root_key!r}.")
        roots = self.approved_roots()
        if root_key not in roots:
            raise V3PathSecurityError(f"Storage root {root_key!r} is not configured.")
        target = self.resolve_under_root(root_key, relative, for_write=True) if str(relative) else roots[root_key]
        if is_protected_artifact_path(target, root=self.project_root) or _is_extra_protected(target):
            raise V3ProtectedPathError(f"Refusing directory creation at protected path: {target.name}")
        target.mkdir(parents=True, exist_ok=True)
        return target

    def disk_status(self, path: Path | None) -> dict[str, Any]:
        if path is None:
            return {"configured": False, "exists": False, "free_bytes": None, "total_bytes": None, "status": "UNCONFIGURED"}
        probe = path if path.exists() else path.parent
        exists = path.exists()
        try:
            if probe.exists():
                usage = shutil.disk_usage(probe)
                return {
                    "configured": True,
                    "exists": exists,
                    "free_bytes": usage.free,
                    "total_bytes": usage.total,
                    "free_gb": round(usage.free / (1024**3), 2),
                    "total_gb": round(usage.total / (1024**3), 2),
                    "status": "AVAILABLE" if exists else "MISSING",
                }
        except OSError:
            pass
        return {"configured": True, "exists": exists, "free_bytes": None, "total_bytes": None, "status": "ACCESS_DENIED" if exists else "MISSING"}

    def storage_report(self) -> list[dict[str, Any]]:
        specs = [
            ("dataset", "Dataset Root", self.config.dataset_root, True),
            ("v3_data", "V3 Application Data", self.config.v3_data_root, False),
            ("backup", "Backup Root", self.config.backup_root, True),
            ("research", "Research Artifacts", self.config.research_root, False),
            ("lab", "Laboratory Workspaces", self.config.lab_root, False),
            ("logs", "V3 Logs", self.config.log_root, False),
            ("cache", "V3 Cache", self.config.cache_root, False),
            ("temp", "V3 Temporary Files", self.config.temp_root, False),
        ]
        out: list[dict[str, Any]] = []
        for key, label, path, read_only in specs:
            info = self.disk_status(path)
            info.update({"key": key, "label": label, "read_only": read_only})
            out.append(info)
        return out
