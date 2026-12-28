"""Bridge to existing TRINETRA v2 protected artifact guard."""

from shield_rca.v2.protected_guard import (
    PROJECT_ROOT,
    PROTECTED_RELATIVE_PATHS,
    assert_not_protected_test_target,
    get_protected_resolved_paths,
    is_protected_artifact_path,
)

__all__ = [
    "PROJECT_ROOT",
    "PROTECTED_RELATIVE_PATHS",
    "assert_not_protected_test_target",
    "get_protected_resolved_paths",
    "is_protected_artifact_path",
]
