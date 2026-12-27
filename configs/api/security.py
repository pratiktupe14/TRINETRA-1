"""Shared Security, Boundary Validation & Sanitization Utilities for TRINETRA API."""

from __future__ import annotations

import hmac
import ipaddress
import os
import re
import secrets
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Sequence

from fastapi import HTTPException, Request, UploadFile, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_CORS_ORIGINS: tuple[str, ...] = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
)

MAX_UPLOAD_BYTES: int = max(1024, int(os.getenv("TRINETRA_MAX_UPLOAD_BYTES", str(25 * 1024 * 1024))))
MAX_CSV_ROWS: int = max(100, int(os.getenv("TRINETRA_MAX_CSV_ROWS", "250000")))
MAX_CSV_COLS: int = max(10, int(os.getenv("TRINETRA_MAX_CSV_COLS", "512")))
MAX_WS_CLIENTS: int = max(1, int(os.getenv("TRINETRA_MAX_WS_CLIENTS", "32")))

SAFE_PCAP_ROOTS: tuple[Path, ...] = (
    (PROJECT_ROOT / "data").resolve(),
    (PROJECT_ROOT / "tests" / "fixtures").resolve(),
    (PROJECT_ROOT / "artifacts").resolve(),
    Path(tempfile.gettempdir()).resolve(),
)

_FILENAME_TOKEN_RE = re.compile(r"[^A-Za-z0-9._-]+")
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_HOSTNAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?$")
_BPF_FORBIDDEN_RE = re.compile(r"[;&|`$\r\n\x00<>]")

_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def get_allowed_cors_origins() -> list[str]:
    """Return explicit CORS origins from TRINETRA_CORS_ORIGINS or safe local defaults."""
    raw = os.getenv("TRINETRA_CORS_ORIGINS", "").strip()
    if not raw:
        return list(DEFAULT_CORS_ORIGINS)
    origins = [o.strip().rstrip("/") for o in raw.split(",") if o.strip() and o.strip() != "*"]
    return origins or list(DEFAULT_CORS_ORIGINS)


def is_origin_allowed(origin: str | None) -> bool:
    """Validate browser Origin header against explicit local allowlist."""
    if not origin:
        return True
    norm = origin.strip().rstrip("/")
    return norm in get_allowed_cors_origins()


def get_configured_local_token() -> str:
    """Return configured local API operator token from environment, or empty string if unset."""
    return os.getenv("TRINETRA_LOCAL_AUTH_TOKEN", "").strip()


_LOCAL_TOKEN_PATH: Path = PROJECT_ROOT / "artifacts" / "runtime_logs" / ".trinetra_operator_token"
_CACHED_EPHEMERAL_TOKEN: str | None = None
_CACHED_EPHEMERAL_TOKEN_FOR: Path | None = None


def _get_local_token_path() -> Path:
    """Return active local operator token storage path (supports isolated test override)."""
    override = os.getenv("TRINETRA_OPERATOR_TOKEN_PATH", "").strip()
    if override:
        return Path(override)
    return _LOCAL_TOKEN_PATH


def get_or_create_local_operator_token() -> str:
    """Return active local operator token (env override or auto-provisioned CSPRNG secret).

    Never stored in source code or frontend JS bundles; persists cleanly to an untracked
    runtime file for offline single-host operator authorization.
    """
    global _CACHED_EPHEMERAL_TOKEN, _CACHED_EPHEMERAL_TOKEN_FOR
    configured = get_configured_local_token()
    if configured:
        return configured
    token_path = _get_local_token_path()
    if token_path.is_file():
        existing = token_path.read_text(encoding="utf-8").strip()
        if len(existing) >= 16:
            _CACHED_EPHEMERAL_TOKEN = existing
            _CACHED_EPHEMERAL_TOKEN_FOR = token_path
            return existing
    if _CACHED_EPHEMERAL_TOKEN and _CACHED_EPHEMERAL_TOKEN_FOR == token_path:
        return _CACHED_EPHEMERAL_TOKEN
    import secrets
    token = secrets.token_urlsafe(32)
    try:
        token_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = token_path.with_suffix(".tmp")
        tmp.write_text(token, encoding="utf-8")
        os.replace(tmp, token_path)
    except OSError:
        pass
    _CACHED_EPHEMERAL_TOKEN = token
    _CACHED_EPHEMERAL_TOKEN_FOR = token_path
    return token


def is_sensitive_mutation_request(method: str, path: str) -> bool:
    """Return True for sensitive state-mutating operations that ALWAYS require local operator auth."""
    if method.upper() not in _MUTATING_METHODS:
        return False
    p = path.rstrip("/") or "/"
    sensitive_prefixes = (
        "/api/v1/approvals/",
        "/api/v1/incidents",
        "/api/v1/rlm/",
        "/api/v1/correlation/assets",
        "/api/v1/shadow/",
        "/api/v1/monitor/live/",
        "/simulate/",
        "/webhook/",
    )
    if p in ("/run", "/trace/replay") or any(p == pref.rstrip("/") or p.startswith(pref) for pref in sensitive_prefixes):
        return True
    return False


def extract_bearer_or_token(headers: AnyMapping) -> str | None:
    """Extract bearer or X-TRINETRA-Token credential from HTTP/WS headers."""
    auth = headers.get("authorization") or headers.get("Authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    custom = headers.get("x-trinetra-token") or headers.get("X-TRINETRA-Token")
    return custom.strip() if isinstance(custom, str) and custom.strip() else None


_WS_TICKET_TTL_S: float = 30.0
_MAX_WS_TICKETS: int = 256
_WS_TICKETS: dict[str, float] = {}
_WS_TICKET_LOCK = threading.Lock()


def issue_ws_ticket(ttl_seconds: float = _WS_TICKET_TTL_S) -> str:
    """Issue a short-lived, single-use CSPRNG WebSocket ticket bound to an authenticated operator session."""
    now = time.monotonic()
    ttl = max(1.0, min(float(ttl_seconds), 120.0))
    ticket = secrets.token_urlsafe(24)
    with _WS_TICKET_LOCK:
        expired = [k for k, exp in _WS_TICKETS.items() if exp <= now]
        for k in expired:
            _WS_TICKETS.pop(k, None)
        if len(_WS_TICKETS) >= _MAX_WS_TICKETS:
            oldest = min(_WS_TICKETS.items(), key=lambda item: item[1])[0]
            _WS_TICKETS.pop(oldest, None)
        _WS_TICKETS[ticket] = now + ttl
    return ticket


def consume_ws_ticket(ticket: str | None) -> bool:
    """Validate and atomically consume a single-use WebSocket authentication ticket."""
    if not isinstance(ticket, str) or len(ticket.strip()) < 16:
        return False
    tok = ticket.strip()
    now = time.monotonic()
    with _WS_TICKET_LOCK:
        expired = [k for k, exp in _WS_TICKETS.items() if exp <= now]
        for k in expired:
            _WS_TICKETS.pop(k, None)
        exp_ts = _WS_TICKETS.pop(tok, None)
        if exp_ts is None:
            return False
        return exp_ts > now


def verify_optional_local_token(headers: AnyMapping) -> bool:
    """Verify TRINETRA_LOCAL_AUTH_TOKEN when explicitly enforced globally for all mutations."""
    configured = get_configured_local_token()
    if not configured:
        return True
    supplied = extract_bearer_or_token(headers)
    if not supplied:
        return False
    return hmac.compare_digest(supplied, configured)


ALLOWED_ROLES: frozenset[str] = frozenset({"operator", "auditor", "analyst"})


def get_request_role(headers: AnyMapping) -> str:
    """Resolve explicit caller role header (defaults to 'operator' when authenticated)."""
    raw = str(headers.get("x-trinetra-role") or headers.get("X-TRINETRA-Role") or "operator").strip().lower()
    return raw if raw in ALLOWED_ROLES else "viewer"


def verify_role(headers: AnyMapping, allowed_roles: tuple[str, ...] = ("operator",)) -> bool:
    """Check whether caller role is permitted for sensitive operation."""
    return get_request_role(headers) in frozenset(allowed_roles)


def verify_sensitive_operator_token(headers: AnyMapping) -> bool:
    """Strictly verify local operator token on sensitive endpoints with ZERO permissive fallback."""
    expected = get_or_create_local_operator_token()
    supplied = extract_bearer_or_token(headers)
    if not supplied or not expected:
        return False
    return hmac.compare_digest(supplied, expected)


def sanitize_filename_token(raw: str, max_len: int = 80, fallback: str = "report") -> str:
    """Sanitize identifier before placing inside Content-Disposition filename."""
    cleaned = _FILENAME_TOKEN_RE.sub("_", str(raw or "").strip()).strip("._")
    if not cleaned:
        return fallback
    return cleaned[:max_len]


def sanitize_request_id(raw: str | None) -> str:
    """Return clean correlation request ID."""
    if raw and _REQUEST_ID_RE.match(raw.strip()):
        return raw.strip()
    return uuid.uuid4().hex[:16]


def validate_ip_or_host(value: str, field_name: str = "target_ip") -> str:
    """Validate IPv4/IPv6 address or safe hostname and reject wildcards/shell chars."""
    txt = str(value or "").strip()
    if not txt or len(txt) > 253:
        raise ValueError(f"{field_name} cannot be empty or exceed 253 characters")
    if txt.lower() in {"0.0.0.0", "::", "*", "none", "null", "unknown"}:
        raise ValueError(f"{field_name} cannot be wildcard or reserved placeholder '{txt}'")
    try:
        ipaddress.ip_address(txt)
        return txt
    except ValueError:
        if _HOSTNAME_RE.match(txt):
            return txt
        raise ValueError(f"Invalid {field_name} format: '{txt}'")


def validate_bpf_filter(bpf: str) -> str:
    """Ensure BPF filter string is bounded and free of shell/control metacharacters."""
    txt = str(bpf or "").strip()
    if not txt:
        raise ValueError("bpf_filter cannot be empty")
    if len(txt) > 256:
        raise ValueError("bpf_filter exceeds maximum length (256 characters)")
    if _BPF_FORBIDDEN_RE.search(txt):
        raise ValueError("bpf_filter contains forbidden control or shell characters")
    return txt


def validate_pcap_path(
    raw_path: str,
    allowed_roots: Sequence[Path] = SAFE_PCAP_ROOTS,
) -> Path:
    """Validate and confine PCAP replay path to approved dataset/fixture/temp directories."""
    if not raw_path or "\x00" in raw_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid PCAP path parameter.",
        )

    candidate_raw = Path(raw_path)
    if candidate_raw.is_absolute():
        candidate_joined = candidate_raw
    else:
        candidate_joined = PROJECT_ROOT / candidate_raw

    try:
        resolved = candidate_joined.resolve(strict=False)
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed PCAP path.",
        ) from exc

    in_allowed_root = False
    for root in allowed_roots:
        r_root = root.resolve(strict=False)
        if resolved == r_root or r_root in resolved.parents:
            in_allowed_root = True
            break

    if not in_allowed_root:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: pcap_path is outside approved dataset/fixture replay directories.",
        )

    if resolved.suffix.lower() not in (".pcap", ".pcapng"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported capture extension for replay. Only .pcap and .pcapng are permitted.",
        )

    if not resolved.exists() or not resolved.is_file():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"PCAP file not found: {raw_path}",
        )

    return resolved


async def read_bounded_upload(upload: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    """Stream-read an uploaded file in chunks with strict memory/size bounds."""
    chunks: list[bytes] = []
    total = 0
    chunk_size = 1024 * 1024  # 1 MiB
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail={
                    "error": "PayloadTooLarge",
                    "message": f"Uploaded file exceeds maximum allowed size ({max_bytes // (1024 * 1024)} MB).",
                },
            )
        chunks.append(chunk)
    if total > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={
                "error": "PayloadTooLarge",
                "message": f"Uploaded file exceeds maximum allowed size ({max_bytes // (1024 * 1024)} MB).",
            },
        )
    content = b"".join(chunks)
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "EmptyFileError",
                "message": "Uploaded file is empty (0 bytes).",
            },
        )
    return content


def validate_pcap_magic(content: bytes) -> None:
    """Validate standard libpcap / pcapng file header magic bytes before parsing."""
    if len(content) < 24:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error": "CorruptedTelemetry",
                "message": "Uploaded PCAP payload is truncated (<24 bytes).",
            },
        )
    magic = content[:4]
    valid_magics = {
        b"\xd4\xc3\xb2\xa1",
        b"\xa1\xb2\xc3\xd4",
        b"\x4d\x3c\xb2\xa1",
        b"\xa1\xb2\x3c\x4d",
        b"\x0a\x0d\x0d\x0a",  # pcapng Section Header Block
    }
    if magic not in valid_magics:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "error": "CorruptedTelemetry",
                "message": "Invalid PCAP/PCAPNG file header magic bytes.",
            },
        )


try:
    from typing import Mapping as _Mapping
    AnyMapping = _Mapping[str, str]
except Exception:  # pragma: no cover
    AnyMapping = dict


class SecurityBoundaryMiddleware(BaseHTTPMiddleware):
    """Enforces correlation IDs, origin checks, optional local auth token, and HTTP security headers."""

    async def dispatch(self, request: Request, call_next):
        req_id = sanitize_request_id(request.headers.get("X-Request-ID"))
        request.state.request_id = req_id

        # Enforce Origin allowlist and optional local token on mutating endpoints
        if request.method in _MUTATING_METHODS:
            origin = request.headers.get("origin")
            if origin and not is_origin_allowed(origin):
                return JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={
                        "error": "ForbiddenOrigin",
                        "message": "Origin is not permitted by local CORS security policy.",
                        "request_id": req_id,
                    },
                    headers={"X-Request-ID": req_id},
                )
            if is_sensitive_mutation_request(request.method, request.url.path):
                if not verify_sensitive_operator_token(request.headers):
                    return JSONResponse(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        content={
                            "error": "Unauthorized",
                            "message": "Authenticated local operator token required (X-TRINETRA-Token or Bearer) for sensitive operations.",
                            "request_id": req_id,
                        },
                        headers={"X-Request-ID": req_id},
                    )
            elif not verify_optional_local_token(request.headers):
                return JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={
                        "error": "Unauthorized",
                        "message": "Valid local operator authentication token required.",
                        "request_id": req_id,
                    },
                    headers={"X-Request-ID": req_id},
                )

        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "connect-src 'self' ws: wss: http://localhost:* http://127.0.0.1:*; "
            "img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self'"
        )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response


def configure_app_security_and_health(app) -> None:
    """Attach global non-leaking exception handlers and /health readiness probe."""
    import logging
    from fastapi.exceptions import RequestValidationError
    from starlette.exceptions import HTTPException as StarletteHTTPException

    sec_logger = logging.getLogger("trinetra.api.security")

    if not any(getattr(r, "path", None) in ("/health", "/api/v1/health") for r in app.routes):
        def _build_health_payload():
            global_token_set = bool(get_configured_local_token())
            return {
                "status": "ok",
                "safe_mode": os.getenv("SAFE_MODE", "true").strip().lower() in ("true", "1", "yes"),
                "offline_only": os.getenv("TRINETRA_OFFLINE_ONLY", "true").strip().lower() in ("true", "1", "yes"),
                "auth_token_enabled": global_token_set,
                "global_mutation_token_env_set": global_token_set,
                "sensitive_auth_enforced": True,
                "sensitive_auth_mode": "mandatory_local_operator_token",
                "sensitive_auth_header": "X-TRINETRA-Token or Authorization: Bearer",
                "auth_scope_summary": (
                    "Sensitive operational mutations (14 routes) and POST /api/v1/auth/operator-verify "
                    "unconditionally enforce the local operator token (HTTP 401); auth_token_enabled "
                    "indicates whether optional TRINETRA_LOCAL_AUTH_TOKEN is additionally set globally "
                    "for non-sensitive mutations."
                ),
            }

        @app.get("/health", tags=["Core"])
        def health_probe():
            return _build_health_payload()

        @app.get("/api/v1/health", tags=["Core"])
        def api_health_probe():
            return _build_health_payload()

    if not any(getattr(r, "path", None) == "/api/v1/auth/operator-verify" for r in app.routes):
        @app.post("/api/v1/auth/operator-verify", tags=["Core"])
        def verify_operator_session(request: Request):
            if not verify_sensitive_operator_token(request.headers):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or missing local operator token.",
                )
            return {
                "authenticated": True,
                "auth_mode": "LOCAL_OPERATOR_TOKEN",
                "safe_mode": os.getenv("SAFE_MODE", "true").strip().lower() in ("true", "1", "yes"),
                "ws_ticket": issue_ws_ticket(),
                "ws_ticket_ttl_seconds": int(_WS_TICKET_TTL_S),
            }

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception_handler(request: Request, exc: StarletteHTTPException):
        req_id = getattr(request.state, "request_id", None) or sanitize_request_id(request.headers.get("X-Request-ID"))
        detail = exc.detail
        if exc.status_code >= 500:
            sec_logger.error("HTTP %s [%s] on %s: %s", exc.status_code, req_id, request.url.path, detail)
            safe_detail = "Internal server error. Inspect server logs with request_id for details."
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": safe_detail, "request_id": req_id},
                headers={"X-Request-ID": req_id},
            )
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": detail, "request_id": req_id},
            headers={"X-Request-ID": req_id},
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_exception_handler(request: Request, exc: RequestValidationError):
        req_id = getattr(request.state, "request_id", None) or sanitize_request_id(request.headers.get("X-Request-ID"))
        sanitized_errors = []
        for err in exc.errors()[:25]:
            sanitized_errors.append({
                "loc": err.get("loc"),
                "msg": err.get("msg"),
                "type": err.get("type"),
            })
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": sanitized_errors, "request_id": req_id},
            headers={"X-Request-ID": req_id},
        )

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, exc: Exception):
        req_id = getattr(request.state, "request_id", None) or sanitize_request_id(request.headers.get("X-Request-ID"))
        sec_logger.exception("Unhandled API exception [%s] on %s %s", req_id, request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "InternalServerError",
                "detail": "An unexpected internal error occurred.",
                "request_id": req_id,
            },
            headers={"X-Request-ID": req_id},
        )

