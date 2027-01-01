"""Modular Optional Offline AI Model Pack Manager (Phase 9.19.4).

Manages standalone `TRINETRA-AI-Pack/` directories cleanly outside Core binaries:
    TRINETRA-AI-Pack/
        manifest.json
        models/
        scalers/
        schemas/
        metadata/
        checksums/
        licenses/

Security & Governance invariants:
- NEVER executes arbitrary pickle or untrusted joblib code.
- Allowed safe formats: PyTorch `.pt` loaded strictly with `weights_only=True` on CPU,
  and deterministic JSON coefficient artifacts (`.json`).
- Rejects `.pkl`, `.joblib` (unless explicitly marked disabled/metadata-only), symlinks,
  path traversal, unknown feature contracts, and SHA-256 mismatches.
- Reports `MODEL_PACK_UNAVAILABLE` honestly when no AI Pack is installed.
- Keeps operational `cyberheal.db` and protected `artifacts/world_model/` untouched.
- Zero automatic model promotion (`RESEARCH_ONLY`).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
import zipfile
from pathlib import Path
from typing import Any

from shield_rca.v3.core.exceptions import V3PathSecurityError
from shield_rca.v3.core.paths import is_reparse_or_symlink
from shield_rca.v3.core.portable_paths import PortablePaths, get_portable_paths

PACK_SCHEMA_VERSION = "trinetra-ai-pack-v1"
REQUIRED_DIRS: tuple[str, ...] = (
    "models",
    "scalers",
    "schemas",
    "metadata",
    "checksums",
    "licenses",
)
TRUSTED_PUBLISHERS: frozenset[str] = frozenset(
    {
        "TRINETRA Research Team",
        "TRINETRA Local Verified Build",
    }
)
SAFE_MODEL_EXTENSIONS: frozenset[str] = frozenset({".pt", ".json"})
FORBIDDEN_EXTENSIONS: frozenset[str] = frozenset(
    {".pkl", ".pickle", ".joblib", ".exe", ".dll", ".pyd", ".ps1", ".bat", ".sh"}
)
VALID_FEATURE_CONTRACTS: dict[str, int] = {
    "network_state_280d": 280,
    "ctu13_state_65d": 65,
    "flow_features_78d": 78,
    "packet_features_18d": 18,
    "legacy_feature_31d": 31,
    "net_behaviour_v3": 8,
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _parse_semver_tuple(ver: str) -> tuple[int, int, int]:
    core = ver.strip().split("-", 1)[0]
    parts = (core.split(".") + ["0", "0", "0"])[:3]
    out: list[int] = []
    for p in parts:
        digits = "".join(ch for ch in p if ch.isdigit())
        out.append(int(digits) if digits else 0)
    return (out[0], out[1], out[2])


def _resolve_pack_file(pack_root: Path, rel_path: str) -> Path:
    rel = Path(rel_path)
    if rel.is_absolute() or ".." in rel.parts or "\x00" in rel_path:
        raise V3PathSecurityError(f"Unsafe pack path rejected: {rel_path!r}")
    root_res = pack_root.resolve()
    cur = root_res
    for part in rel.parts:
        cur = cur / part
        if (cur.exists() or is_reparse_or_symlink(cur)) and is_reparse_or_symlink(cur):
            raise V3PathSecurityError(f"Symlink/junction inside AI pack refused: {part}")
    full = (root_res / rel).resolve()
    try:
        full.relative_to(root_res)
    except ValueError as exc:
        raise V3PathSecurityError(f"Path escapes AI pack root: {rel_path!r}") from exc
    return full


def load_safe_pt_state_dict(path: Path) -> dict[str, Any]:
    """Load PyTorch tensor weights strictly with `weights_only=True` on CPU."""
    if path.suffix.lower() != ".pt":
        raise ValueError(f"Expected .pt safe tensor file, got {path.suffix!r}")
    import torch

    obj = torch.load(str(path), map_location="cpu", weights_only=True)
    if not isinstance(obj, dict):
        raise ValueError(f"Unexpected checkpoint payload type: {type(obj).__name__}")
    return obj


class OfflineAIPackManager:
    """Validates, registers, rolls back, and inspects optional Offline AI Model Packs."""

    def __init__(self, paths: PortablePaths | None = None, *, app_version: str = "3.0.0-research-preview") -> None:
        self.paths = paths or get_portable_paths(mode="installed")
        self.app_version = app_version

    @property
    def registry_path(self) -> Path:
        return self.paths.subdir("models") / "ai_pack_registry.json"

    @property
    def history_path(self) -> Path:
        return self.paths.subdir("models") / "ai_pack_registry_history.json"

    def default_pack_dir(self) -> Path:
        env = os.environ.get("TRINETRA_AI_PACK_DIR", "").strip()
        if env:
            return Path(env).expanduser().resolve()
        return self.paths.subdir("models") / "TRINETRA-AI-Pack"

    def get_status(self) -> dict[str, Any]:
        """Return honest current AI Pack status (`MODEL_PACK_UNAVAILABLE` when absent)."""
        if self.registry_path.exists():
            try:
                reg = json.loads(self.registry_path.read_text(encoding="utf-8"))
                pack_root = Path(reg.get("pack_root", ""))
                if pack_root.exists() and (pack_root / "manifest.json").exists():
                    return {
                        "status": "AVAILABLE_REGISTERED",
                        "pack_id": reg.get("pack_id"),
                        "pack_version": reg.get("pack_version"),
                        "pack_root": str(pack_root),
                        "model_count": len(reg.get("models", [])),
                        "verified_at_utc": reg.get("verified_at_utc"),
                        "promotion_status": "RESEARCH_ONLY",
                        "models": reg.get("models", []),
                    }
            except Exception as exc:
                return {"status": "MODEL_PACK_CORRUPTED", "error": str(exc), "model_count": 0}
        default_dir = self.default_pack_dir()
        if not (default_dir / "manifest.json").exists():
            return {
                "status": "MODEL_PACK_UNAVAILABLE",
                "pack_root": str(default_dir),
                "model_count": 0,
                "message": "Optional TRINETRA-AI-Pack is not installed. Core application runs normally without it.",
                "promotion_status": "RESEARCH_ONLY",
                "models": [],
            }
        return {
            "status": "PACK_DETECTED_UNREGISTERED",
            "pack_root": str(default_dir),
            "model_count": 0,
            "promotion_status": "RESEARCH_ONLY",
            "models": [],
        }

    def validate_pack(self, pack_dir: Path | str) -> dict[str, Any]:
        """Perform strict structural, provenance, schema, extension, and SHA-256 validation."""
        root = Path(pack_dir).expanduser().resolve()
        if not root.exists():
            return {"valid": False, "status": "MODEL_PACK_UNAVAILABLE", "errors": [f"Pack directory missing: {root}"]}

        errors: list[str] = []
        warnings: list[str] = []

        for d in REQUIRED_DIRS:
            if not (root / d).is_dir():
                errors.append(f"Missing required directory: {d}/")

        manifest_path = root / "manifest.json"
        if not manifest_path.is_file():
            return {"valid": False, "status": "MANIFEST_MISSING", "errors": [*errors, "Missing manifest.json"]}

        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            return {"valid": False, "status": "MANIFEST_INVALID_JSON", "errors": [str(exc)]}

        if manifest.get("schema_version") != PACK_SCHEMA_VERSION:
            errors.append(f"Unsupported schema_version: {manifest.get('schema_version')!r}")

        publisher = str(manifest.get("publisher") or "").strip()
        if publisher not in TRUSTED_PUBLISHERS:
            errors.append(f"Untrusted publisher rejected: {publisher!r}")

        cur_v = _parse_semver_tuple(self.app_version)
        min_v = _parse_semver_tuple(str(manifest.get("min_trinetra_version", "3.0.0")))
        max_v = _parse_semver_tuple(str(manifest.get("max_trinetra_version", "3.99.99")))
        if not (min_v <= cur_v <= max_v):
            errors.append(f"Incompatible TRINETRA version {self.app_version} (requires {min_v}..{max_v})")

        # Load checksums file if present
        cs_map: dict[str, str] = {}
        cs_file = root / "checksums" / "SHA256SUMS.txt"
        if cs_file.is_file():
            for line in cs_file.read_text(encoding="utf-8").splitlines():
                parts = line.strip().split(None, 1)
                if len(parts) == 2:
                    cs_map[parts[1].replace("\\", "/")] = parts[0].lower()
        else:
            warnings.append("checksums/SHA256SUMS.txt missing; relying solely on manifest checksums.")

        # Scan all files to forbid unsafe/executable/pickle formats
        for p in root.rglob("*"):
            if p.is_file() and p.suffix.lower() in FORBIDDEN_EXTENSIONS:
                errors.append(f"Forbidden unsafe serialization or executable file rejected: {p.name}")

        validated_models: list[dict[str, Any]] = []
        total_bytes = 0
        for m in manifest.get("models", []):
            mid = str(m.get("model_id") or "").strip()
            rel = str(m.get("relative_path") or "").replace("\\", "/").strip()
            exp_sha = str(m.get("sha256") or "").lower().strip()
            fc = str(m.get("feature_contract") or "").strip()
            in_dim = m.get("input_dim")
            dist_auth = bool(m.get("distribution_authorized", False))

            if not mid or not rel or not exp_sha:
                errors.append(f"Incomplete model entry in manifest: {m!r}")
                continue
            if not dist_auth:
                errors.append(f"Model {mid} lacks distribution_authorized=true.")
                continue
            if fc not in VALID_FEATURE_CONTRACTS:
                errors.append(f"Model {mid} has unknown feature_contract {fc!r} (zero-padding refused).")
                continue
            if in_dim is not None and int(in_dim) != VALID_FEATURE_CONTRACTS[fc]:
                errors.append(f"Model {mid} input_dim={in_dim} mismatches {fc} ({VALID_FEATURE_CONTRACTS[fc]}).")
                continue

            try:
                fp = _resolve_pack_file(root, rel)
            except V3PathSecurityError as exc:
                errors.append(str(exc))
                continue

            if fp.suffix.lower() not in SAFE_MODEL_EXTENSIONS:
                errors.append(f"Model {mid} uses disallowed extension {fp.suffix!r} (only .pt/.json allowed).")
                continue
            if not fp.is_file():
                errors.append(f"Model file missing: {rel}")
                continue
            actual_sha = sha256_file(fp).lower()
            if actual_sha != exp_sha:
                errors.append(f"SHA-256 mismatch for {mid}: expected {exp_sha[:12]} got {actual_sha[:12]}")
                continue
            if rel in cs_map and cs_map[rel] != actual_sha:
                errors.append(f"SHA256SUMS.txt mismatch for {rel}")
                continue

            sz = fp.stat().st_size
            total_bytes += sz
            validated_models.append({
                "model_id": mid,
                "architecture": str(m.get("architecture", "unknown")),
                "feature_contract": fc,
                "input_dim": VALID_FEATURE_CONTRACTS[fc],
                "output_dim": int(m.get("output_dim", VALID_FEATURE_CONTRACTS[fc])),
                "relative_path": rel,
                "sha256": actual_sha,
                "size_bytes": sz,
                "device": "cpu",
                "estimated_ram_mb": round(max(16.0, (sz / (1024 ** 2)) * 4.0 + 16.0), 1),
                "promotion_status": "RESEARCH_ONLY",
            })

        return {
            "valid": len(errors) == 0,
            "status": "VALID" if len(errors) == 0 else "VALIDATION_FAILED",
            "pack_id": manifest.get("pack_id"),
            "pack_version": manifest.get("pack_version"),
            "publisher": publisher,
            "pack_root": str(root),
            "model_count": len(validated_models),
            "total_model_bytes": total_bytes,
            "estimated_total_ram_mb": round(sum(x["estimated_ram_mb"] for x in validated_models), 1),
            "cpu_supported": True,
            "errors": errors,
            "warnings": warnings,
            "models": validated_models,
        }

    def register_pack(self, pack_dir: Path | str) -> dict[str, Any]:
        """Validate and register an authorized AI pack locally (with previous-registry backup for rollback)."""
        check = self.validate_pack(pack_dir)
        if not check["valid"]:
            return check
        self.paths.ensure_dirs()
        hist: list[dict[str, Any]] = []
        if self.history_path.exists():
            try:
                hist = json.loads(self.history_path.read_text(encoding="utf-8"))
            except Exception:
                hist = []
        if self.registry_path.exists():
            try:
                hist.append(json.loads(self.registry_path.read_text(encoding="utf-8")))
                self.history_path.write_text(json.dumps(hist[-10:], indent=2), encoding="utf-8")
            except Exception:
                pass
        reg = {
            "pack_id": check["pack_id"],
            "pack_version": check["pack_version"],
            "publisher": check["publisher"],
            "pack_root": check["pack_root"],
            "verified_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "cpu_supported": True,
            "promotion_status": "RESEARCH_ONLY",
            "models": check["models"],
        }
        tmp = self.registry_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(reg, indent=2), encoding="utf-8")
        tmp.replace(self.registry_path)
        return {"status": "REGISTERED", "registry_path": str(self.registry_path), **reg}

    def unregister_pack(self, *, remove_files: bool = False) -> dict[str, Any]:
        """Safely unregister the current AI pack (optionally removing copy inside data_root/models ONLY)."""
        prev: dict[str, Any] | None = None
        if self.registry_path.exists():
            prev = json.loads(self.registry_path.read_text(encoding="utf-8"))
            self.registry_path.unlink()
        removed_dir = False
        if remove_files and prev and prev.get("pack_root"):
            pr = Path(prev["pack_root"]).resolve()
            models_dir = self.paths.subdir("models").resolve()
            try:
                pr.relative_to(models_dir)
                if pr.exists() and pr != models_dir:
                    shutil.rmtree(pr)
                    removed_dir = True
            except ValueError:
                pass  # Never delete external pack directories outside data_root/models!
        return {"status": "UNREGISTERED", "removed_files": removed_dir}

    def rollback_registration(self) -> dict[str, Any]:
        """Restore the previous registered AI pack pointer from history."""
        if not self.history_path.exists():
            return {"status": "NO_ROLLBACK_HISTORY"}
        hist = json.loads(self.history_path.read_text(encoding="utf-8"))
        if not hist:
            return {"status": "NO_ROLLBACK_HISTORY"}
        prev = hist.pop()
        self.history_path.write_text(json.dumps(hist, indent=2), encoding="utf-8")
        self.registry_path.write_text(json.dumps(prev, indent=2), encoding="utf-8")
        return {
            "status": "ROLLED_BACK",
            "restored_pack_id": prev.get("pack_id"),
            "restored_version": prev.get("pack_version"),
        }

    def install_pack_from_zip(self, zip_path: Path | str, *, confirmed: bool = False) -> dict[str, Any]:
        """Safely extract, validate, and atomically register an optional AI Pack ZIP archive."""
        if not confirmed:
            raise PermissionError("Explicit user confirmation (confirmed=True) is required to install an AI pack.")
        zp = Path(zip_path).expanduser().resolve()
        if not zp.is_file():
            return {"status": "PACKAGE_MISSING", "errors": [f"Archive not found: {zp}"]}
        if zp.suffix.lower() != ".zip":
            return {"status": "INVALID_ARCHIVE", "errors": ["Only .zip AI pack archives are supported."]}

        models_root = self.paths.subdir("models")
        models_root.mkdir(parents=True, exist_ok=True)
        stage_dir = models_root / f"_staging_{int(time.time() * 1000)}"
        try:
            with zipfile.ZipFile(str(zp), "r") as zf:
                bad = zf.testzip()
                if bad is not None:
                    return {"status": "CORRUPTED_ARCHIVE", "errors": [f"CRC error on archive member: {bad}"]}
                total_uncompressed = 0
                for info in zf.infolist():
                    name = info.filename.replace("\\", "/")
                    if name.startswith("/") or ".." in Path(name).parts or ":" in name:
                        return {"status": "UNSAFE_ARCHIVE_MEMBER", "errors": [f"Traversal member rejected: {name}"]}
                    if Path(name).suffix.lower() in FORBIDDEN_EXTENSIONS:
                        return {"status": "UNSAFE_ARCHIVE_MEMBER", "errors": [f"Forbidden member rejected: {name}"]}
                    total_uncompressed += info.file_size
                if total_uncompressed > 2 * 1024 * 1024 * 1024:
                    return {"status": "ARCHIVE_TOO_LARGE", "errors": ["Uncompressed AI pack exceeds 2 GiB safety limit."]}
                zf.extractall(str(stage_dir))

            # Locate manifest.json (either at root or single wrapper folder TRINETRA-AI-Pack/)
            if (stage_dir / "manifest.json").is_file():
                extracted_root = stage_dir
            else:
                candidates = [c for c in stage_dir.iterdir() if c.is_dir() and (c / "manifest.json").is_file()]
                if len(candidates) != 1:
                    return {"status": "MANIFEST_MISSING", "errors": ["Archive must contain exactly one manifest.json at root or top folder."]}
                extracted_root = candidates[0]

            check = self.validate_pack(extracted_root)
            if not check["valid"]:
                return check

            target_dir = models_root / f"TRINETRA-AI-Pack-{check['pack_version']}"
            if target_dir.exists():
                backup_dir = models_root / f"_backup_{check['pack_version']}_{int(time.time())}"
                shutil.move(str(target_dir), str(backup_dir))
            shutil.move(str(extracted_root), str(target_dir))
            return self.register_pack(target_dir)
        except zipfile.BadZipFile as exc:
            return {"status": "CORRUPTED_ARCHIVE", "errors": [str(exc)]}
        finally:
            if stage_dir.exists():
                shutil.rmtree(stage_dir, ignore_errors=True)
