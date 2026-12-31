"""Narrowly-Scoped Native Desktop Bridge for Universal Viewer (Phase 9.19.3).

Wraps `shield_rca.v3.network_intelligence.universal_viewer` with:
- Allowlisted root enforcement & overwrite confirmation
- Formula neutralization, secret redaction, Unicode preservation, SHA-256 verification
- Zero unrestricted filesystem access exposed to frontend code
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from shield_rca.v3.core.portable_paths import PortablePaths
from shield_rca.v3.network_intelligence.universal_viewer import (
    export_rows,
    get_supported_formats,
    parse_uploaded_bytes,
)


class DesktopViewerBridge:
    """Controlled open/save helper for desktop Universal Viewer workflows."""

    def __init__(self, paths: PortablePaths) -> None:
        self.paths = paths

    def supported_formats(self) -> dict[str, Any]:
        return get_supported_formats()

    def import_selected_file(self, file_path: Path, *, fmt: str, max_rows: int = 5000) -> dict[str, Any]:
        p = Path(file_path).resolve()
        if not p.exists() or not p.is_file():
            raise FileNotFoundError(f"Selected file does not exist: {p.name}")
        return parse_uploaded_bytes(p.read_bytes(), fmt=fmt, filename=p.name, max_rows=max_rows)

    def save_export_to_approved_root(
        self,
        rows: list[dict[str, Any]],
        *,
        fmt: str,
        filename: str,
        overwrite_confirmed: bool = False,
        redact: bool = True,
    ) -> dict[str, Any]:
        self.paths.ensure_dirs()
        target = self.paths.resolve_safe("exports", filename, for_write=True)
        if target.exists() and not overwrite_confirmed:
            raise FileExistsError(f"Destination exists and overwrite was not confirmed: {target.name}")
        # Refuse low-disk writes (< 50 MB free)
        free_mb = self.paths.disk_free_mb("exports")
        if free_mb is not None and free_mb < 50.0:
            raise OSError(f"Insufficient disk space in exports root ({free_mb:.1f} MB free < 50 MB)")
        return export_rows(
            rows,
            fmt=fmt,
            out_path=target,
            allowed_roots=[self.paths.subdir("exports").resolve()],
            redact=redact,
            source_id="desktop_universal_viewer",
        )
