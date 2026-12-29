"""Secure Configuration Parsers (JSON/YAML/INI/TOML/XML/ENV), Secret Redaction & Dependency Graph."""

from __future__ import annotations

import configparser
import hashlib
import json
import re
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import yaml

_SECRET_KEYS = ("password", "secret", "token", "api_key", "apikey", "private_key", "credential")


def redact_config_dict(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {
            k: ("[REDACTED]" if any(sk in str(k).lower() for sk in _SECRET_KEYS) else redact_config_dict(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [redact_config_dict(x) for x in obj]
    return obj


def validate_config_text(fmt: str, text: str, *, required_keys: list[str] | None = None) -> dict[str, Any]:
    """Validate disposable config securely without code execution; redact secret keys."""
    f = fmt.strip().lower()
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    try:
        if f == "json":
            parsed = json.loads(text)
        elif f in ("yaml", "yml"):
            parsed = yaml.safe_load(text)
        elif f == "toml":
            parsed = tomllib.loads(text)
        elif f == "ini":
            cp = configparser.ConfigParser()
            cp.read_string(text)
            parsed = {s: dict(cp.items(s)) for s in cp.sections()}
        elif f == "xml":
            if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
                return {"valid": False, "format": f, "error": "XXE_DOCTYPE_REJECTED", "sha256": sha}
            root = ET.fromstring(text)
            parsed = {root.tag: {c.tag: c.text for c in root}}
        elif f == "env":
            parsed = {}
            for line in text.splitlines():
                ln = line.strip()
                if not ln or ln.startswith("#"):
                    continue
                if "=" not in ln:
                    return {"valid": False, "format": f, "error": f"MALFORMED_ENV_LINE:{ln[:24]}", "sha256": sha}
                k, v = ln.split("=", 1)
                parsed[k.strip()] = v.strip()
        else:
            return {"valid": False, "format": f, "error": f"UNSUPPORTED_FORMAT:{f}", "sha256": sha}
    except Exception as exc:
        return {"valid": False, "format": f, "error": f"{type(exc).__name__}: {str(exc)[:120]}", "sha256": sha}

    if not isinstance(parsed, dict):
        return {"valid": False, "format": f, "error": "ROOT_NOT_MAPPING", "sha256": sha}
    missing = [k for k in (required_keys or []) if k not in parsed]
    if missing:
        return {"valid": False, "format": f, "error": f"MISSING_KEYS:{missing}", "sha256": sha, "redacted": redact_config_dict(parsed)}
    return {"valid": True, "format": f, "missing": [], "sha256": sha, "redacted": redact_config_dict(parsed)}


def restore_config_atomic(target: Path, backup_bytes: bytes, *, preserve_extra_keys: bool = True) -> dict[str, Any]:
    """Atomic disposable JSON config restore preserving unrelated valid keys where eligible."""
    good = json.loads(backup_bytes.decode("utf-8"))
    if preserve_extra_keys and target.exists():
        try:
            cur = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(cur, dict):
                for k, v in cur.items():
                    if k not in good:
                        good[k] = v
        except Exception:
            pass
    tmp = target.with_suffix(target.suffix + ".tmp")
    out_bytes = json.dumps(good, indent=2, sort_keys=True).encode("utf-8")
    tmp.write_bytes(out_bytes)
    tmp.replace(target)
    return {"restored": True, "sha256": hashlib.sha256(out_bytes).hexdigest(), "keys": sorted(good.keys())}


def analyze_dependency_graph(nodes: dict[str, list[str]]) -> dict[str, Any]:
    """Detect missing dependencies, cycles, and single points of failure."""
    missing = sorted({d for deps in nodes.values() for d in deps if d not in nodes})
    cycles: list[str] = []
    visiting: set[str] = set()
    visited: set[str] = set()

    def _dfs(n: str) -> None:
        if n in visiting:
            cycles.append(n)
            return
        if n in visited or n not in nodes:
            return
        visiting.add(n)
        for d in nodes[n]:
            _dfs(d)
        visiting.remove(n)
        visited.add(n)

    for k in nodes:
        _dfs(k)

    in_deg: dict[str, int] = {k: 0 for k in nodes}
    for deps in nodes.values():
        for d in deps:
            if d in in_deg:
                in_deg[d] += 1
    spofs = sorted(k for k, v in in_deg.items() if v >= 2)
    return {"node_count": len(nodes), "missing_dependencies": missing, "cycles": sorted(set(cycles)), "single_points_of_failure": spofs, "healthy": not missing and not cycles}
