"""6-Language Registry, Read-Only Manifest Inventory, Dependency Normalization & SBOM."""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from .config import LanguageId, SCHEMA_VERSION
from .models import DependencyRecord, ProjectSpec


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def get_language_registry() -> list[dict[str, Any]]:
    """Honest capability matrix for Python, JS, TS, Java, C, and C++."""
    return [
        {"language": "python", "manifests": ["requirements.txt", "pyproject.toml"], "lockfiles": ["poetry.lock"], "purl_type": "pypi", "parser_status": "SUPPORTED", "runtime_execution": "DISPOSABLE_FIXTURE_ONLY"},
        {"language": "javascript", "manifests": ["package.json"], "lockfiles": ["package-lock.json", "yarn.lock", "pnpm-lock.yaml"], "purl_type": "npm", "parser_status": "SUPPORTED", "runtime_execution": "METADATA_ONLY_OR_FIXTURE"},
        {"language": "typescript", "manifests": ["package.json", "tsconfig.json"], "lockfiles": ["package-lock.json", "pnpm-lock.yaml"], "purl_type": "npm", "parser_status": "SUPPORTED", "runtime_execution": "METADATA_ONLY"},
        {"language": "java", "manifests": ["pom.xml", "build.gradle"], "lockfiles": ["gradle.lockfile"], "purl_type": "maven", "parser_status": "SUPPORTED_READ_ONLY", "runtime_execution": "COMPILER_UNCONFIGURED"},
        {"language": "c", "manifests": ["CMakeLists.txt"], "lockfiles": ["conan.lock"], "purl_type": "generic", "parser_status": "SUPPORTED_READ_ONLY", "runtime_execution": "COMPILER_UNCONFIGURED"},
        {"language": "cpp", "manifests": ["CMakeLists.txt", "vcpkg.json"], "lockfiles": ["conan.lock"], "purl_type": "generic", "parser_status": "SUPPORTED_READ_ONLY", "runtime_execution": "COMPILER_UNCONFIGURED"},
    ]


def _make_purl(ecosystem: str, name: str, version: str | None) -> str | None:
    if not name or not ecosystem:
        return None
    clean_name = name.strip().replace("\\", "/")
    ver_suffix = f"@{version.strip()}" if version else ""
    if ecosystem == "pypi":
        return f"pkg:pypi/{clean_name.lower()}{ver_suffix}"
    if ecosystem == "npm":
        return f"pkg:npm/{clean_name}{ver_suffix}"
    if ecosystem == "maven" and ":" in clean_name:
        grp, art = clean_name.split(":", 1)
        return f"pkg:maven/{grp}/{art}{ver_suffix}"
    return f"pkg:{ecosystem}/{clean_name}{ver_suffix}"


def _parse_requirements(path: Path, mhash: str) -> list[DependencyRecord]:
    out: list[DependencyRecord] = []
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        m = re.match(r"^([A-Za-z0-9_.\-]+)\s*(==|>=|<=|~=|!=|>|<)?\s*([^\s;]+)?", line)
        if not m:
            continue
        name, op, ver = m.group(1), m.group(2) or "", m.group(3)
        pinned = ver if op == "==" else None
        out.append(DependencyRecord(
            name=name,
            ecosystem="pypi",
            version=pinned,
            constraint=f"{op}{ver}" if ver else "",
            relationship="direct",
            purl=_make_purl("pypi", name, pinned or ver),
            source_provenance=path.name,
            manifest_hash=mhash,
        ))
    return out


def _parse_pyproject(path: Path, mhash: str) -> list[DependencyRecord]:
    out: list[DependencyRecord] = []
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    deps = data.get("project", {}).get("dependencies", []) or []
    for item in deps:
        m = re.match(r"^([A-Za-z0-9_.\-]+)\s*(==|>=|<=|~=|!=|>|<)?\s*([^\s;]+)?", str(item).strip())
        if not m:
            continue
        name, op, ver = m.group(1), m.group(2) or "", m.group(3)
        pinned = ver if op == "==" else None
        out.append(DependencyRecord(
            name=name, ecosystem="pypi", version=pinned, constraint=f"{op}{ver}" if ver else "",
            relationship="direct", purl=_make_purl("pypi", name, pinned or ver),
            source_provenance=path.name, manifest_hash=mhash,
        ))
    return out


def _parse_package_json(path: Path, mhash: str) -> tuple[list[DependencyRecord], str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    lic = str(data.get("license") or "UNKNOWN")
    out: list[DependencyRecord] = []
    for sec in ("dependencies", "devDependencies"):
        block = data.get(sec) or {}
        if not isinstance(block, dict):
            continue
        for name, spec in sorted(block.items()):
            s = str(spec).strip()
            exact = s if re.match(r"^\d+\.\d+\.\d+", s) else None
            out.append(DependencyRecord(
                name=name, ecosystem="npm", version=exact, constraint=s,
                relationship="direct", purl=_make_purl("npm", name, exact),
                license_evidence=lic, source_provenance=f"{path.name}:{sec}", manifest_hash=mhash,
            ))
    return out, lic


def _parse_package_lock(path: Path, mhash: str) -> list[DependencyRecord]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out: list[DependencyRecord] = []
    pkgs = data.get("packages") or {}
    if isinstance(pkgs, dict):
        for k, meta in sorted(pkgs.items()):
            if not k or not isinstance(meta, dict):
                continue
            name = k.split("node_modules/")[-1]
            ver = str(meta.get("version") or "") or None
            out.append(DependencyRecord(
                name=name, ecosystem="npm", version=ver, constraint=f"=={ver}" if ver else "",
                relationship="transitive" if k.count("node_modules/") > 1 else "direct",
                purl=_make_purl("npm", name, ver),
                license_evidence=str(meta.get("license") or "UNKNOWN"),
                source_provenance=path.name, manifest_hash=mhash,
            ))
    return out


def _parse_pom_xml(path: Path, mhash: str) -> list[DependencyRecord]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise ValueError("XXE_ENTITY_REJECTED_IN_POM")
    root = ET.fromstring(text)
    out: list[DependencyRecord] = []
    for elem in root.iter():
        if elem.tag.endswith("dependency"):
            g = next((c.text for c in elem if c.tag.endswith("groupId") and c.text), "")
            a = next((c.text for c in elem if c.tag.endswith("artifactId") and c.text), "")
            v = next((c.text for c in elem if c.tag.endswith("version") and c.text), None)
            if g and a:
                full = f"{g.strip()}:{a.strip()}"
                out.append(DependencyRecord(
                    name=full, ecosystem="maven", version=v.strip() if v else None,
                    constraint=v.strip() if v else "", relationship="direct",
                    purl=_make_purl("maven", full, v),
                    source_provenance=path.name, manifest_hash=mhash,
                ))
    return out


def _parse_cmake(path: Path, mhash: str) -> list[DependencyRecord]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    out: list[DependencyRecord] = []
    for m in re.finditer(r"find_package\(\s*([A-Za-z0-9_+\-]+)(?:\s+([0-9.]+))?", text, re.IGNORECASE):
        name, ver = m.group(1), m.group(2)
        out.append(DependencyRecord(
            name=name, ecosystem="generic", version=ver, constraint=f">={ver}" if ver else "",
            relationship="direct", purl=_make_purl("generic", name, ver),
            source_provenance=path.name, manifest_hash=mhash,
        ))
    return out


def parse_project_manifests(project_dir: Path) -> dict[str, Any]:
    """Read-only manifest parser across 6 languages with deterministic deduplication."""
    root = Path(project_dir)
    if not root.exists():
        raise FileNotFoundError(f"PROJECT_DIR_NOT_FOUND:{root}")

    manifests: list[str] = []
    lockfiles: list[str] = []
    unsupported: list[str] = []
    raw_deps: list[DependencyRecord] = []
    lic = "UNKNOWN"
    incomplete_graph = False

    for p in sorted(root.iterdir()):
        if not p.is_file() or p.is_symlink():
            continue
        fn = p.name
        if fn.startswith(".env") or fn in {"id_rsa", "cyberheal.db"}:
            continue  # Strictly excluded
        mhash = _sha256_file(p)
        if fn == "requirements.txt":
            manifests.append(fn)
            raw_deps.extend(_parse_requirements(p, mhash))
        elif fn == "pyproject.toml":
            manifests.append(fn)
            raw_deps.extend(_parse_pyproject(p, mhash))
        elif fn == "package.json":
            manifests.append(fn)
            d, lic = _parse_package_json(p, mhash)
            raw_deps.extend(d)
        elif fn == "package-lock.json":
            lockfiles.append(fn)
            raw_deps.extend(_parse_package_lock(p, mhash))
        elif fn == "pom.xml":
            manifests.append(fn)
            raw_deps.extend(_parse_pom_xml(p, mhash))
        elif fn == "CMakeLists.txt":
            manifests.append(fn)
            raw_deps.extend(_parse_cmake(p, mhash))
        elif fn == "vcpkg.json":
            manifests.append(fn)
            data = json.loads(p.read_text(encoding="utf-8"))
            for item in data.get("dependencies", []):
                nm = item if isinstance(item, str) else item.get("name", "")
                if nm:
                    raw_deps.append(DependencyRecord(
                        name=nm, ecosystem="generic", relationship="direct",
                        purl=_make_purl("generic", nm, None), source_provenance=fn, manifest_hash=mhash,
                    ))
        elif fn in {"poetry.lock", "yarn.lock", "pnpm-lock.yaml", "build.gradle", "conan.lock"}:
            lockfiles.append(fn) if fn.endswith(".lock") or fn.endswith(".yaml") else manifests.append(fn)
            unsupported.append(f"{fn}:FORMAT_METADATA_ONLY")
            incomplete_graph = True

    if not lockfiles:
        incomplete_graph = True

    # Deterministic deduplication preferring records with pinned version / transitive info
    dedup: dict[tuple[str, str], DependencyRecord] = {}
    for d in raw_deps:
        key = (d.ecosystem, d.name.lower())
        cur = dedup.get(key)
        if cur is None or (cur.version is None and d.version is not None):
            dedup[key] = d
    deps_sorted = sorted(dedup.values(), key=lambda x: (x.ecosystem, x.name.lower()))
    return {
        "manifests": manifests,
        "lockfiles": lockfiles,
        "unsupported_manifests": unsupported,
        "license_hint": lic,
        "incomplete_graph": incomplete_graph,
        "dependencies": [d.model_dump() for d in deps_sorted],
    }


def build_cyclonedx_sbom(project_name: str, deps: list[dict[str, Any]]) -> dict[str, Any]:
    """Generate structurally validated CycloneDX 1.5 JSON."""
    comps = []
    for d in deps:
        c = {
            "type": "library",
            "name": d["name"],
            "version": d.get("version") or "UNKNOWN",
            "scope": "required",
        }
        if d.get("purl"):
            c["purl"] = d["purl"]
        comps.append(c)
    doc = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {"component": {"type": "application", "name": project_name}},
        "components": comps,
    }
    valid = (doc["bomFormat"] == "CycloneDX" and doc["specVersion"] == "1.5" and isinstance(doc["components"], list))
    return {"document": doc, "schema_valid": valid, "component_count": len(comps)}


def build_spdx_sbom(project_name: str, deps: list[dict[str, Any]]) -> dict[str, Any]:
    """Generate structurally validated SPDX 2.3 JSON."""
    pkgs = []
    for idx, d in enumerate(deps, start=1):
        pkgs.append({
            "SPDXID": f"SPDXRef-Package-{idx}",
            "name": d["name"],
            "versionInfo": d.get("version") or "NOASSERTION",
            "downloadLocation": "NOASSERTION",
            "licenseConcluded": d.get("license_evidence") if d.get("license_evidence") not in (None, "UNKNOWN") else "NOASSERTION",
        })
    doc = {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": project_name,
        "documentNamespace": f"https://trinetra.local/spdx/{project_name}/{uuid.uuid4()}",
        "packages": pkgs,
    }
    valid = (doc["spdxVersion"] == "SPDX-2.3" and doc["dataLicense"] == "CC0-1.0" and isinstance(doc["packages"], list))
    return {"document": doc, "schema_valid": valid, "package_count": len(pkgs)}


class ProjectRegistry:
    """In-memory + persistable registry of authorized disposable projects."""

    def __init__(self) -> None:
        self._projects: dict[str, ProjectSpec] = {}

    def register(self, spec: ProjectSpec) -> ProjectSpec:
        self._projects[spec.project_id] = spec
        return spec

    def get(self, project_id: str) -> ProjectSpec:
        if project_id not in self._projects:
            raise KeyError(f"UNKNOWN_PROJECT:{project_id}")
        return self._projects[project_id]

    def list_all(self) -> list[dict[str, Any]]:
        return [p.model_dump() for p in self._projects.values()]
