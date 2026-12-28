"""Untrusted-input security guards for Phase 9.0D streaming ingestion."""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath

from shield_rca.v2.protected_guard import is_protected_artifact_path
from shield_rca.v3.core.exceptions import V3PathSecurityError, V3ProtectedPathError
from shield_rca.v3.core.paths import is_reparse_or_symlink

BLOCKED_EXECUTABLE_EXTS = frozenset(
    {".exe", ".dll", ".sys", ".bat", ".cmd", ".ps1", ".vbs", ".msi", ".scr", ".com", ".sh", ".elf", ".so"}
)

INCOMPLETE_EXTS = frozenset({".crdownload", ".part", ".tmp"})


def validate_archive_member_name(member: str) -> str:
    """Reject traversal, absolute paths, drive letters, and executable members."""
    norm = member.replace("\\", "/")
    p = PurePosixPath(norm)
    if p.is_absolute() or ".." in p.parts or (":" in norm[:3]):
        raise V3PathSecurityError(f"Unsafe archive member path rejected: {member!r}")
    if p.suffix.lower() in BLOCKED_EXECUTABLE_EXTS:
        raise V3PathSecurityError(f"Executable archive member refused: {member!r}")
    return norm


def validate_source_file(path: Path) -> None:
    if is_reparse_or_symlink(path):
        raise V3PathSecurityError(f"Symlink/junction source refused: {path.name}")
    name_low = path.name.lower()
    if any(name_low.endswith(ext) for ext in INCOMPLETE_EXTS):
        raise V3PathSecurityError(f"Incomplete/unconfirmed download refused: {path.name}")
    if path.suffix.lower() in BLOCKED_EXECUTABLE_EXTS:
        raise V3PathSecurityError(f"Executable input file refused: {path.name}")
    if not path.exists() or not path.is_file():
        raise V3PathSecurityError(f"Input file missing or not regular file: {path.name}")


def validate_output_parquet_path(path: Path, allowed_root: Path) -> Path:
    resolved = path.resolve()
    root = allowed_root.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise V3PathSecurityError("Output Parquet path escapes approved 12_processed root.") from exc
    if is_protected_artifact_path(resolved):
        raise V3ProtectedPathError(f"Refusing write to protected artifact: {resolved.name}")
    if resolved.suffix.lower() != ".parquet":
        raise V3PathSecurityError("Processed output must use .parquet extension.")
    return resolved


def check_html_disguised_file(path: Path) -> bool:
    with open(path, "rb") as f:
        head = f.read(256).lstrip().lower()
    ext = path.suffix.lower()
    if ext in {".html", ".htm", ".xml", ".owl", ".svg"}:
        return False
    return head.startswith((b"<!doctype html", b"<html"))
