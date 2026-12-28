"""Typed exceptions for TRINETRA v3.0 foundation."""

from __future__ import annotations


class V3FoundationError(Exception):
    """Base error for TRINETRA v3 foundation."""

    code: str = "V3_FOUNDATION_ERROR"
    http_status: int = 500

    def __init__(self, message: str, *, detail: dict | None = None):
        super().__init__(message)
        self.message = message
        self.detail = detail or {}


class V3ConfigError(V3FoundationError):
    code = "V3_CONFIG_ERROR"
    http_status = 400


class V3PathSecurityError(V3FoundationError):
    code = "V3_PATH_SECURITY_ERROR"
    http_status = 403


class V3ProtectedPathError(V3PathSecurityError):
    code = "V3_PROTECTED_PATH_ERROR"
    http_status = 403


class V3ResourceGuardError(V3FoundationError):
    code = "V3_RESOURCE_GUARD_ERROR"
    http_status = 503


class V3DatasetError(V3FoundationError):
    code = "V3_DATASET_ERROR"
    http_status = 400


class V3DatasetNotFoundError(V3DatasetError):
    code = "V3_DATASET_NOT_FOUND"
    http_status = 404


class V3JobError(V3FoundationError):
    code = "V3_JOB_ERROR"
    http_status = 409


class V3JobNotFoundError(V3JobError):
    code = "V3_JOB_NOT_FOUND"
    http_status = 404


class V3AuthorizationError(V3FoundationError):
    code = "V3_AUTHORIZATION_ERROR"
    http_status = 403
