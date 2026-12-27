"""Centralized, portable dataset and external archive path resolution for TRINETRA.

Eliminates hard-coded drive-letter assumptions across training, evaluation, API,
and test modules by resolving explicit environment variables first and falling
back gracefully to workspace-relative paths or the local external archive path.
"""

from __future__ import annotations

import os
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_DEFAULT_EXTERNAL_DATA_DIR = Path(r"D:\TRINETRA\file")


def get_external_data_dir() -> Path:
    """Return configured external dataset/archive directory."""
    env_dir = os.getenv("TRINETRA_EXTERNAL_DATA_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    for candidate in (
        _REPO_ROOT / "data" / "external",
        _DEFAULT_EXTERNAL_DATA_DIR,
    ):
        if candidate.exists():
            return candidate
    return _DEFAULT_EXTERNAL_DATA_DIR


def get_cicids2017_archive_path() -> Path:
    """Return configured path to the CIC-IDS2017 ``archive.zip`` dataset."""
    env_path = os.getenv("TRINETRA_CICIDS2017_ZIP", "").strip()
    if env_path:
        return Path(env_path)
    env_ext_dir = os.getenv("TRINETRA_EXTERNAL_DATA_DIR", "").strip()
    if env_ext_dir:
        return Path(env_ext_dir) / "archive.zip"
    ext_dir = get_external_data_dir()
    for candidate in (
        ext_dir / "archive.zip",
        _REPO_ROOT / "data" / "cic_ids2017" / "archive.zip",
        _REPO_ROOT / "artifacts" / "datasets" / "cic_ids2017" / "archive.zip",
        _DEFAULT_EXTERNAL_DATA_DIR / "archive.zip",
    ):
        if candidate.exists():
            return candidate
    return ext_dir / "archive.zip"


def get_cicids2018_dir() -> Path:
    """Return configured directory containing processed CIC-IDS2018 CSV files."""
    env_dir = os.getenv("TRINETRA_CICIDS2018_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    return Path("data/cic_ids2018/processed")


def get_cicids2018_benign_csv() -> Path:
    """Return path to CIC-IDS2018 benign reference CSV used by phase10c evaluation."""
    env_file = os.getenv("TRINETRA_CICIDS2018_BENIGN_CSV", "").strip()
    if env_file:
        return Path(env_file)
    return get_cicids2018_dir() / "Wednesday-28-02-2018_TrafficForML_CICFlowMeter.csv"


def get_ctu13_dir(repo_root: Path | None = None) -> Path:
    """Return configured directory for extracted CTU-13 ``.binetflow`` files."""
    env_dir = os.getenv("TRINETRA_CTU13_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    root = (repo_root or _REPO_ROOT).resolve()
    ext = get_external_data_dir()
    for cand in (
        root / "data" / "ctu13",
        ext / "CTU13" / "CTU13" / "CTU-13-Dataset",
        ext / "CTU13" / "CTU-13-Dataset",
        _DEFAULT_EXTERNAL_DATA_DIR / "CTU13" / "CTU13" / "CTU-13-Dataset",
    ):
        if cand.exists() and cand.is_dir():
            return cand
    return root / "data" / "ctu13"


def get_ctu13_zip_path() -> Path:
    """Return configured path to the CTU-13 archive ``CTU13.zip``."""
    env_path = os.getenv("TRINETRA_CTU13_ZIP", "").strip()
    if env_path:
        return Path(env_path)
    env_ext_dir = os.getenv("TRINETRA_EXTERNAL_DATA_DIR", "").strip()
    if env_ext_dir:
        return Path(env_ext_dir) / "CTU13.zip"
    ext_dir = get_external_data_dir()
    for candidate in (
        ext_dir / "CTU13.zip",
        _REPO_ROOT / "data" / "ctu13" / "CTU13.zip",
        _DEFAULT_EXTERNAL_DATA_DIR / "CTU13.zip",
    ):
        if candidate.exists():
            return candidate
    return ext_dir / "CTU13.zip"


def get_allowed_netflow_roots(repo_root: Path | None = None) -> tuple[Path, ...]:
    """Return deduplicated resolved root directories permitted for NetFlow discovery/replay."""
    root = (repo_root or _REPO_ROOT).resolve()
    candidates = [
        root,
        get_external_data_dir().resolve(),
        get_ctu13_dir(root).resolve(),
        get_ctu13_zip_path().resolve().parent,
    ]
    seen: list[Path] = []
    for p in candidates:
        if p not in seen:
            seen.append(p)
    return tuple(seen)
