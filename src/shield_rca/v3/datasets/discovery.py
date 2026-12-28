"""Bounded dataset directory discovery (excludes reports/metadata/99_unclassified)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from shield_rca.v3.core.paths import is_reparse_or_symlink
from shield_rca.v3.datasets.classification import EXCLUDED_DIRS


def discover_dataset_files(dataset_root: Path, *, max_files: int = 5000) -> dict[str, Any]:
    """Walk approved dataset_root safely without following symlinks/junctions."""
    if not dataset_root.exists():
        return {
            "exists": False,
            "physical_files": 0,
            "quarantined_files": 0,
            "incomplete_downloads": [],
            "unconfirmed_downloads": [],
            "files": [],
            "truncated": False,
        }

    files: list[dict[str, Any]] = []
    quarantined = 0
    incomplete: list[str] = []
    unconfirmed: list[str] = []
    truncated = False

    for dirpath, dirnames, filenames in os.walk(dataset_root, followlinks=False):
        rel_dir = Path(dirpath).relative_to(dataset_root)
        top = rel_dir.parts[0] if rel_dir.parts else ""
        # Skip symlinks/junctions
        dirnames[:] = sorted(d for d in dirnames if not is_reparse_or_symlink(Path(dirpath) / d))
        if top in {"13_reports", "11_metadata"}:
            dirnames[:] = []
            continue
        for fn in sorted(filenames):
            fp = Path(dirpath) / fn
            if is_reparse_or_symlink(fp):
                continue
            rel = fp.relative_to(dataset_root).as_posix()
            if top == "99_unclassified":
                quarantined += 1
                continue
            if len(files) >= max_files:
                truncated = True
                break
            try:
                sz = os.lstat(fp).st_size
            except OSError:
                continue
            fn_low = fn.lower()
            if fn_low.endswith(".part"):
                incomplete.append(rel)
            elif fn_low.endswith(".crdownload"):
                unconfirmed.append(rel)
            files.append({"relative_path": rel, "size_bytes": sz, "category_dir": top, "ext": fp.suffix.lower()})
        if truncated:
            break

    return {
        "exists": True,
        "physical_files": len(files),
        "quarantined_files": quarantined,
        "incomplete_downloads": incomplete,
        "unconfirmed_downloads": unconfirmed,
        "files": files,
        "truncated": truncated,
        "excluded_dirs": sorted(EXCLUDED_DIRS),
    }
