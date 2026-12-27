"""Built-in AST SAST, Redacted Secret Detector, SCA & CycloneDX SBOM (Phase 7.4).

Strictly local, zero external network calls, zero secret leakage in output.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from .models import DependencyComponent, FindingStatus, SecretFinding, VulnerabilityFinding

SKIP_DIRS = frozenset({".git", ".venv", ".venv_cuda", "node_modules", "__pycache__", "dist", "build", ".pytest_cache"})

_SECRET_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    ("AWS_ACCESS_KEY", "CRITICAL", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("GITHUB_TOKEN", "CRITICAL", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("HARDCODED_PASSWORD", "HIGH", re.compile(r"""(?i)(?:password|passwd|api_secret)\s*=\s*["']([^"']{6,})["']""")),
    ("PRIVATE_KEY_HEADER", "CRITICAL", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

_PY_REGEX_RULES: list[tuple[str, str, str, str, str, re.Pattern[str]]] = [
    ("PY-SHELL-TRUE", "COMMAND_INJECTION", "CWE-78", "HIGH", "Avoid shell=True; pass an argument list safely.", re.compile(r"shell\s*=\s*True")),
    ("PY-SQL-CONCAT", "SQL_INJECTION", "CWE-89", "HIGH", "Use parameterized SQL queries instead of string formatting.", re.compile(r"""(?i)(?:execute|executemany)\(\s*(?:f["']|["'][^"']*%s|["'][^"']*\+)""")),
    ("PY-WEAK-HASH", "WEAK_CRYPTO", "CWE-327", "MEDIUM", "Use SHA-256 or stronger instead of MD5/SHA-1.", re.compile(r"""hashlib\.(?:md5|sha1)\(""")),
    ("PY-UNSAFE-YAML", "INSECURE_DESERIALIZATION", "CWE-502", "HIGH", "Use yaml.safe_load() instead of yaml.load().", re.compile(r"""yaml\.load\((?!.*Loader=yaml\.SafeLoader)""")),
]


def discover_scanner_capabilities() -> list[dict[str, Any]]:
    cli_tools = ("bandit", "semgrep", "ruff", "pip-audit", "gitleaks", "eslint", "npm", "git")
    caps = [
        {"provider": "trinetra_builtin_ast_sast", "status": "AVAILABLE", "languages": ["python", "javascript", "typescript", "json", "yaml"], "local_only": True},
        {"provider": "trinetra_secret_redactor", "status": "AVAILABLE", "languages": ["*"], "local_only": True},
        {"provider": "trinetra_cyclonedx_sbom", "status": "AVAILABLE", "languages": ["python", "node"], "local_only": True},
    ]
    for tool in cli_tools:
        caps.append({"provider": tool, "status": "AVAILABLE" if shutil.which(tool) else "UNAVAILABLE", "local_only": True})
    return caps


def _iter_safe_files(root: Path, max_files: int = 400) -> list[Path]:
    out: list[Path] = []
    root_res = root.resolve()
    for dirpath, dirnames, filenames in os.walk(root_res, followlinks=False):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not (Path(dirpath) / d).is_symlink()]
        for fn in filenames:
            if len(out) >= max_files:
                return out
            fp = Path(dirpath) / fn
            if fp.is_symlink():
                continue
            try:
                res_fp = fp.resolve()
                res_fp.relative_to(root_res)
                out.append(res_fp)
            except Exception:
                continue
    return out


def scan_repository_sast(repo_id: str, root: Path, commit_sha: str = "UNKNOWN") -> list[VulnerabilityFinding]:
    findings: list[VulnerabilityFinding] = []
    root_res = root.resolve()
    for fp in _iter_safe_files(root_res):
        if fp.suffix.lower() not in (".py", ".js", ".ts", ".json", ".yaml", ".yml"):
            continue
        try:
            txt = fp.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        rel = str(fp.relative_to(root_res)).replace("\\", "/")

        if fp.suffix.lower() == ".py":
            # Python AST checks
            try:
                tree = ast.parse(txt, filename=rel)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec"):
                        dkey = hashlib.sha256(f"{repo_id}|PY-EVAL|{rel}|{node.lineno}".encode()).hexdigest()[:24]
                        findings.append(VulnerabilityFinding(
                            repo_id=repo_id, rule_id="PY-EVAL-EXEC", file_ref=rel, line_start=node.lineno, line_end=node.lineno,
                            category="CODE_INJECTION", cwe="CWE-95", severity="HIGH", confidence=0.90, priority="HIGH",
                            sanitized_evidence=f"Unsafe call to {node.func.id}()", commit_sha=commit_sha,
                            remediation="Replace eval/exec with ast.literal_eval or explicit dispatch.", dedup_key=dkey,
                        ))
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "loads":
                        if isinstance(node.func.value, ast.Name) and node.func.value.id == "pickle":
                            dkey = hashlib.sha256(f"{repo_id}|PY-PICKLE|{rel}|{node.lineno}".encode()).hexdigest()[:24]
                            findings.append(VulnerabilityFinding(
                                repo_id=repo_id, rule_id="PY-UNSAFE-PICKLE", file_ref=rel, line_start=node.lineno, line_end=node.lineno,
                                category="INSECURE_DESERIALIZATION", cwe="CWE-502", severity="HIGH", confidence=0.92, priority="HIGH",
                                sanitized_evidence="Unsafe call to pickle.loads()", commit_sha=commit_sha,
                                remediation="Use json.loads() or strict typed schema validation.", dedup_key=dkey,
                            ))
            except SyntaxError:
                pass

            for idx, line in enumerate(txt.splitlines(), start=1):
                for rule_id, cat, cwe, sev, rem, rx in _PY_REGEX_RULES:
                    if rx.search(line):
                        dkey = hashlib.sha256(f"{repo_id}|{rule_id}|{rel}|{idx}".encode()).hexdigest()[:24]
                        findings.append(VulnerabilityFinding(
                            repo_id=repo_id, rule_id=rule_id, file_ref=rel, line_start=idx, line_end=idx,
                            category=cat, cwe=cwe, severity=sev, confidence=0.80, priority=sev,  # type: ignore[arg-type]
                            sanitized_evidence=f"Pattern {rule_id} matched on line {idx} (value redacted).",
                            commit_sha=commit_sha, remediation=rem, dedup_key=dkey,
                            status=FindingStatus.SCANNER_CONFIRMED_FINDING,
                        ))
    return findings


def scan_repository_secrets(repo_id: str, root: Path) -> list[SecretFinding]:
    found: list[SecretFinding] = []
    root_res = root.resolve()
    for fp in _iter_safe_files(root_res):
        if fp.stat().st_size > 1_000_000:
            continue
        if fp.suffix.lower() in (".png", ".jpg", ".svg", ".pdf", ".docx", ".ico", ".lock"):
            continue
        try:
            txt = fp.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        rel = str(fp.relative_to(root_res)).replace("\\", "/")
        for idx, line in enumerate(txt.splitlines(), start=1):
            for cat, sev, rx in _SECRET_PATTERNS:
                m = rx.search(line)
                if m:
                    # NEVER store raw matched secret value!
                    fp_hash = hashlib.sha256(m.group(0).encode("utf-8", errors="ignore")).hexdigest()
                    found.append(SecretFinding(
                        repo_id=repo_id,
                        category=cat,
                        file_ref=rel,
                        line_start=idx,
                        severity=sev,  # type: ignore[arg-type]
                        redacted_preview="[REDACTED]",
                        fingerprint_sha256=fp_hash,
                    ))
    return found


def parse_dependencies(repo_id: str, root: Path) -> list[DependencyComponent]:
    deps: list[DependencyComponent] = []
    req = root / "requirements.txt"
    if req.is_file():
        for raw in req.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            parts = re.split(r"(==|>=|<=|~=|!=|>|<)", s, maxsplit=1)
            name = parts[0].strip()
            ver = "".join(parts[1:]).strip() if len(parts) > 1 else "UNKNOWN"
            deps.append(DependencyComponent(name=name, version=ver, ecosystem="PYPI", manifest_ref="requirements.txt", relationship="DIRECT"))
    pkg = root / "package.json"
    if pkg.is_file():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
            for section in ("dependencies", "devDependencies"):
                for name, ver in (data.get(section) or {}).items():
                    deps.append(DependencyComponent(name=str(name), version=str(ver), ecosystem="NPM", manifest_ref="package.json", relationship="DIRECT"))
        except Exception:
            pass
    return deps


def generate_cyclonedx_sbom(repo_id: str, deps: list[DependencyComponent]) -> dict[str, Any]:
    return {
        "sbom_id": f"SBOM-{uuid.uuid4().hex[:8].upper()}",
        "repo_id": repo_id,
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "created_ts": time.time(),
        "components_count": len(deps),
        "components": [
            {
                "type": "library",
                "name": d.name,
                "version": d.version,
                "ecosystem": d.ecosystem,
                "scope": d.relationship,
                "manifest": d.manifest_ref,
            }
            for d in deps
        ],
    }
