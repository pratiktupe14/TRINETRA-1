"""TRINETRA v3.0 Standalone Windows Desktop Runtime (Phase 9.19.3).

Uses Microsoft Edge WebView2 (`--app=` standalone desktop window) + existing React/Vite `dist/`
+ managed loopback FastAPI sidecar with per-launch CSPRNG session auth and strict parent-owned
process lifecycle. Zero business logic duplicated; SAFE_MODE=True enforced.
"""

from shield_rca.v3.desktop.backend_manager import ManagedBackend
from shield_rca.v3.desktop.first_run import FirstRunSetupManager
from shield_rca.v3.desktop.single_instance import SingleInstanceGuard

__all__ = ["FirstRunSetupManager", "ManagedBackend", "SingleInstanceGuard"]
