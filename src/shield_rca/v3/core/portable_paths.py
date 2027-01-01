"""Portable Filesystem Abstraction & Optional Safe Migration Assistant (Phase 9.19.3).

Extends TRINETRA v3.0 core path safety (reusing `is_reparse_or_symlink` and protected-path
checks from `shield_rca.v3.core.paths`) without modifying existing development defaults.

Supported runtime modes:
- `development`: Repository-relative workspace (honors explicit D: env overrides if set).
- `portable`: Self-contained `<app_root>/data` layout (no D: drive required).
- `installed`: Windows per-user standard `%LOCALAPPDATA%\\TRINETRA\\` (no admin required).
- `test`: Explicit isolated temp directory (never touches operational DBs/artifacts).
- `research`: Configurable research/dataset roots with strict read-only dataset defaults.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from shield_rca.v3.core.exceptions import V3PathSecurityError, V3ProtectedPathError
from shield_rca.v3.core.paths import is_reparse_or_symlink

VALID_RUNTIME_MODES: frozenset[str] = frozenset(
    {"development", "portable", "installed", "test", "research"}
)

USER_DATA_SUBDIRS: tuple[str, ...] = (
    "config",
    "databases",
    "models",
    "datasets",
    "processed",
    "logs",
    "reports",
    "exports",
    "backups",
    "cache",
    "temp",
)

_PROTECTED_NAMES: frozenset[str] = frozenset(
    {
        "best_model.pt",
        "state_scaler.joblib",
        "cyberheal.db",
        ".trinetra_operator_token",
    }
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _windows_long_path(path: Path) -> Path:
    """Apply extended-length prefix only when an absolute Windows path approaches MAX_PATH."""
    s = str(path)
    if os.name == "nt" and len(s) >= 248 and not s.startswith("\\\\?\\"):
        return Path("\\\\?\\" + s)
    return path


def resolve_default_user_data_root(mode: str = "installed", app_root: Path | None = None) -> Path:
    """Resolve the writable per-user data root without assuming any D: drive exists."""
    m = mode.strip().lower()
    if m not in VALID_RUNTIME_MODES:
        raise ValueError(f"Invalid TRINETRA runtime mode: {mode!r}")

    env_override = os.environ.get("TRINETRA_DATA_ROOT", "").strip()
    if env_override:
        return Path(env_override).expanduser().resolve()

    if m == "portable":
        base = (app_root or Path(__file__).resolve().parents[4]).resolve()
        return base / "data"

    if m == "test":
        tmp_base = os.environ.get("TRINETRA_TEST_DATA_ROOT", "").strip()
        if tmp_base:
            return Path(tmp_base).expanduser().resolve()
        return Path(os.environ.get("TEMP", str(Path.cwd()))) / "trinetra_isolated_test_data"

    # `installed`, `development`, `research` fallback cleanly to platform standard dir
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app:
            return Path(local_app) / "TRINETRA"
        return Path.home() / "AppData" / "Local" / "TRINETRA"
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    return (Path(xdg) if xdg else Path.home() / ".local" / "share") / "trinetra"


@dataclass(frozen=True)
class PortablePaths:
    """Immutable snapshot of resolved TRINETRA desktop/runtime paths."""

    mode: str
    app_root: Path
    data_root: Path
    dataset_root: Path | None
    model_root: Path | None
    subdirs: dict[str, Path] = field(default_factory=dict)

    def subdir(self, name: str) -> Path:
        if name not in self.subdirs:
            raise V3PathSecurityError(f"Unknown TRINETRA data subdirectory: {name!r}")
        return self.subdirs[name]

    def resolve_safe(self, subdir_name: str, relative: str | Path, *, for_write: bool = False) -> Path:
        """Resolve a relative path strictly inside a declared data subdirectory."""
        root = self.subdir(subdir_name).resolve()
        rel = Path(relative)
        if rel.is_absolute() or ".." in rel.parts or "\x00" in str(relative):
            raise V3PathSecurityError(f"Traversal or unsafe path rejected: {relative!r}")
        candidate = root / rel
        # Reject reparse points / symlinks along ancestors
        cur = root
        for part in rel.parts:
            cur = cur / part
            if (cur.exists() or is_reparse_or_symlink(cur)) and is_reparse_or_symlink(cur):
                raise V3PathSecurityError(f"Symlink/junction refused: {cur.name}")
        resolved = candidate.resolve()
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise V3PathSecurityError(f"Path escapes approved directory {subdir_name!r}") from exc
        if for_write and resolved.name.lower() in _PROTECTED_NAMES and subdir_name != "databases":
            raise V3ProtectedPathError(f"Protected filename refused for write: {resolved.name}")
        return _windows_long_path(resolved)

    def ensure_dirs(self) -> list[str]:
        """Explicitly create writable per-user subdirectories (never called on import)."""
        created: list[str] = []
        for name, path in self.subdirs.items():
            if name == "datasets" and self.dataset_root is not None and path == self.dataset_root:
                continue  # Never create directories inside external read-only dataset roots
            if not path.exists():
                path.mkdir(parents=True, exist_ok=True)
                created.append(name)
        return created

    def disk_free_mb(self, target: str = "data_root") -> float | None:
        p = self.data_root if target == "data_root" else self.subdirs.get(target, self.data_root)
        probe = p if p.exists() else p.parent
        while probe and not probe.exists() and probe.parent != probe:
            probe = probe.parent
        try:
            return round(shutil.disk_usage(probe).free / (1024 ** 2), 2)
        except OSError:
            return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "app_root": str(self.app_root),
            "data_root": str(self.data_root),
            "dataset_root": str(self.dataset_root) if self.dataset_root else None,
            "model_root": str(self.model_root) if self.model_root else None,
            "has_d_drive_dependency": False,
            "subdirs": {k: str(v) for k, v in self.subdirs.items()},
            "data_root_free_mb": self.disk_free_mb("data_root"),
        }


def get_portable_paths(
    *,
    mode: str | None = None,
    app_root: Path | str | None = None,
    data_root: Path | str | None = None,
    dataset_root: Path | str | None = None,
    model_root: Path | str | None = None,
) -> PortablePaths:
    """Build a resolved `PortablePaths` object strictly from explicit args or env vars."""
    eff_mode = (mode or os.environ.get("TRINETRA_MODE") or "development").strip().lower()
    if eff_mode not in VALID_RUNTIME_MODES:
        eff_mode = "development"

    eff_app = Path(app_root or os.environ.get("TRINETRA_HOME") or Path(__file__).resolve().parents[4]).resolve()
    eff_data = Path(data_root).expanduser().resolve() if data_root else resolve_default_user_data_root(eff_mode, eff_app)

    ds_env = str(dataset_root if dataset_root is not None else os.environ.get("TRINETRA_DATASET_ROOT", "")).strip()
    mdl_env = str(model_root if model_root is not None else os.environ.get("TRINETRA_MODEL_ROOT", "")).strip()
    eff_ds = Path(ds_env).expanduser().resolve() if ds_env else None
    eff_mdl = Path(mdl_env).expanduser().resolve() if mdl_env else None

    subdirs = {name: eff_data / name for name in USER_DATA_SUBDIRS}
    return PortablePaths(
        mode=eff_mode,
        app_root=eff_app,
        data_root=eff_data,
        dataset_root=eff_ds,
        model_root=eff_mdl,
        subdirs=subdirs,
    )


def resolve_configured_path(env_var: str, relative_fallback: str | Path, *, base_root: Path | None = None) -> Path:
    """Resolve an env-configurable path relative to `TRINETRA_HOME` / repo root (no hardcoded D:)."""
    raw = os.environ.get(env_var, "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    base = (base_root or Path(os.environ.get("TRINETRA_HOME") or Path(__file__).resolve().parents[4])).resolve()
    return (base / relative_fallback).resolve()


# ------------------------------------------------------------------
# Optional Non-Destructive Migration Assistant
# ------------------------------------------------------------------

def preview_migration(source_dir: Path, target_dir: Path, *, max_files: int = 500) -> dict[str, Any]:
    """Read-only preview of migrating eligible user files without touching source or target."""
    src = source_dir.resolve()
    dst = target_dir.resolve()
    if not src.exists():
        return {"status": "SOURCE_MISSING", "source": str(src), "target": str(dst), "files": [], "total_bytes": 0}
    items: list[dict[str, Any]] = []
    total_bytes = 0
    for p in sorted(src.rglob("*")):
        if not p.is_file() or is_reparse_or_symlink(p):
            continue
        if len(items) >= max_files:
            break
        rel = p.relative_to(src)
        sz = p.stat().st_size
        total_bytes += sz
        dest_p = dst / rel
        items.append({
            "relative_path": str(rel),
            "size_bytes": sz,
            "sha256": _sha256_file(p),
            "target_exists": dest_p.exists(),
        })
    return {
        "status": "PREVIEW_READY",
        "source": str(src),
        "target": str(dst),
        "file_count": len(items),
        "total_bytes": total_bytes,
        "conflicts": sum(1 for x in items if x["target_exists"]),
        "files": items,
    }


def execute_migration(
    source_dir: Path,
    target_dir: Path,
    backup_dir: Path,
    *,
    confirmed: bool = False,
) -> dict[str, Any]:
    """Copy (never move/delete source!) with pre-backup, SHA-256 verification, and rollback manifest."""
    if not confirmed:
        raise PermissionError("Explicit user confirmation (confirmed=True) is required before migration.")
    src = source_dir.resolve()
    dst = target_dir.resolve()
    bkp = backup_dir.resolve()
    plan = preview_migration(src, dst)
    if plan["status"] != "PREVIEW_READY":
        return plan

    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    manifest_dir = bkp / f"migration_{stamp}"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    dst.mkdir(parents=True, exist_ok=True)

    backed_up: list[str] = []
    copied: list[dict[str, str]] = []
    try:
        for item in plan["files"]:
            rel = Path(item["relative_path"])
            if ".." in rel.parts or rel.is_absolute():
                raise V3PathSecurityError(f"Unsafe migration relative path: {rel}")
            sp = src / rel
            dp = dst / rel
            dp.parent.mkdir(parents=True, exist_ok=True)
            if dp.exists():
                bp = manifest_dir / "overwritten" / rel
                bp.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dp, bp)
                backed_up.append(str(rel))
            shutil.copy2(sp, dp)
            dst_sha = _sha256_file(dp)
            if dst_sha != item["sha256"]:
                raise IOError(f"Checksum mismatch after copy: {rel}")
            copied.append({"relative_path": str(rel), "sha256": dst_sha})
    except Exception:
        rollback_migration(manifest_dir, dst, backed_up=backed_up, created=[c["relative_path"] for c in copied])
        raise

    manifest = {
        "timestamp_utc": stamp,
        "source": str(src),
        "target": str(dst),
        "backup_dir": str(manifest_dir),
        "copied": copied,
        "overwritten_backed_up": backed_up,
        "source_preserved": True,
    }
    manifest_path = manifest_dir / "migration_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"status": "MIGRATED_VERIFIED", "manifest_path": str(manifest_path), **manifest}


def rollback_migration(
    manifest_or_dir: Path,
    target_dir: Path,
    *,
    backed_up: list[str] | None = None,
    created: list[str] | None = None,
) -> dict[str, Any]:
    """Restore overwritten target files from backup and remove newly created target copies."""
    dst = target_dir.resolve()
    if manifest_or_dir.is_file():
        m = json.loads(manifest_or_dir.read_text(encoding="utf-8"))
        mdir = manifest_or_dir.parent
        b_list = list(m.get("overwritten_backed_up", []))
        c_list = [c["relative_path"] for c in m.get("copied", [])]
    else:
        mdir = manifest_or_dir.resolve()
        b_list = list(backed_up or [])
        c_list = list(created or [])

    restored = 0
    removed = 0
    b_set = set(b_list)
    for rel_s in c_list:
        if rel_s in b_set:
            continue
        tp = dst / rel_s
        if tp.exists():
            tp.unlink()
            removed += 1
    for rel_s in b_list:
        bp = mdir / "overwritten" / rel_s
        tp = dst / rel_s
        if bp.exists():
            tp.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bp, tp)
            restored += 1
    return {"status": "ROLLED_BACK", "restored": restored, "removed": removed}


def get_default_dataset_root(dev_fallback: str | Path = r"D:\TRINETRA\dataset") -> Path:
    """Resolve optional dataset root without requiring a developer D: drive.

    Precedence:
    1. `TRINETRA_DATASET_ROOT` environment variable
    2. Developer path ONLY when not in `installed`/`portable` mode and the path exists
    3. Writable per-user `<data_root>/datasets`
    """
    env = os.environ.get("TRINETRA_DATASET_ROOT", "").strip()
    if env:
        return Path(env).expanduser()
    mode = os.environ.get("TRINETRA_MODE", "development").strip().lower()
    if mode not in ("installed", "portable"):
        cand = Path(dev_fallback)
        if cand.exists():
            return cand
    return resolve_default_user_data_root(mode=mode if mode in VALID_RUNTIME_MODES else "installed") / "datasets"


def get_default_export_root(subdir: str = "", *, dev_fallback: str | Path | None = None) -> Path:
    """Resolve writable export root inside the per-user data directory (or explicit env override)."""
    env = os.environ.get("TRINETRA_EXPORT_ROOT", "").strip()
    if env:
        base = Path(env).expanduser()
    else:
        mode = os.environ.get("TRINETRA_MODE", "installed").strip().lower()
        if mode not in VALID_RUNTIME_MODES:
            mode = "installed"
        base = resolve_default_user_data_root(mode=mode) / "exports"
    return (base / subdir) if subdir else base


def get_default_research_root(subdir: str = "", *, dev_fallback: str | Path = r"D:\TRINETRA\research\v3") -> Path:
    """Resolve optional research artifacts root without requiring a developer D: drive."""
    env = os.environ.get("TRINETRA_RESEARCH_ROOT", "").strip()
    if env:
        base = Path(env).expanduser()
    else:
        mode = os.environ.get("TRINETRA_MODE", "development").strip().lower()
        cand = Path(dev_fallback)
        if mode not in ("installed", "portable") and cand.exists():
            base = cand
        else:
            base = resolve_default_user_data_root(mode=mode if mode in VALID_RUNTIME_MODES else "installed") / "research"
    return (base / subdir) if subdir else base
