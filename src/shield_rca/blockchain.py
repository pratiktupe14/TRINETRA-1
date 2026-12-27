"""Local SHA-256 Hash-Linked Audit Ledger for CyberHeal / TRINETRA.

Maintains a sequential cryptographic hash chain persisted to `blockchain.json`.
Honesty Boundary: This is a local hash-linked audit log for tamper-evident offline
integrity verification — not a distributed or multi-node consensus blockchain.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Any

from loguru import logger


class SimpleBlockchain:
    """Local SHA-256 hash-linked audit chain with atomic persistence and tamper detection."""

    def __init__(self, ledger_path: str | Path = "blockchain.json") -> None:
        env_ledger = os.getenv("TRINETRA_LEDGER_PATH") if str(ledger_path) == "blockchain.json" else None
        if not env_ledger and str(ledger_path) == "blockchain.json" and os.getenv("TRINETRA_DB_PATH", "").strip():
            env_ledger = str(Path(os.getenv("TRINETRA_DB_PATH", "").strip()).with_name("blockchain.json"))
        self.ledger_path = Path(env_ledger or ledger_path)
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.chain: list[dict[str, Any]] = []
        self._load_or_init()

    def _load_or_init(self) -> None:
        if self.ledger_path.is_file():
            try:
                loaded = json.loads(self.ledger_path.read_text(encoding="utf-8"))
                if isinstance(loaded, list) and len(loaded) > 0:
                    self.chain = loaded
                    return
            except Exception as exc:
                logger.warning("Failed to reload existing hash chain %s: %s", self.ledger_path, exc)
        self.chain = []
        self.create_block(proof=1, previous_hash="0", data="Genesis Block")
        self.save_chain()

    def create_block(self, proof: int, previous_hash: str, data: Any) -> dict[str, Any]:
        block = {
            "index": len(self.chain) + 1,
            "timestamp": time.time(),
            "proof": proof,
            "previous_hash": previous_hash,
            "data": data,
        }
        self.chain.append(block)
        return block

    def get_previous_block(self) -> dict[str, Any]:
        return self.chain[-1]

    def hash(self, block: dict[str, Any]) -> str:
        encoded_block = json.dumps(block, sort_keys=True).encode("utf-8")
        return hashlib.sha256(encoded_block).hexdigest()

    def store_event_hash(self, event_data: dict[str, Any]) -> tuple[str, int]:
        """Compute deterministic SHA-256 of event_data, append hash-linked block, and persist."""
        event_string = json.dumps(event_data, sort_keys=True, default=str)
        event_hash = hashlib.sha256(event_string.encode("utf-8")).hexdigest()

        with self._lock:
            logger.info("[HASH_LEDGER] Storing Event Hash: %s", event_hash)
            previous_block = self.get_previous_block()
            previous_hash = self.hash(previous_block)
            block = self.create_block(1, previous_hash, event_hash)
            self.save_chain()
            return event_hash, int(block["index"])

    def save_chain(self) -> None:
        with self._lock:
            try:
                self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
                tmp_path = self.ledger_path.with_suffix(".json.tmp")
                tmp_path.write_text(json.dumps(self.chain, indent=4), encoding="utf-8")
                os.replace(tmp_path, self.ledger_path)
            except Exception as exc:
                logger.error("Failed to save local hash ledger: %s", exc)

    def verify_chain(self) -> dict[str, Any]:
        """Validate sequential indices and previous_hash links across the loaded ledger."""
        with self._lock:
            if not self.chain:
                return {"valid": False, "blocks": 0, "issues": ["EMPTY_CHAIN"]}
            issues: list[dict[str, Any]] = []
            for idx, blk in enumerate(self.chain):
                expected_idx = idx + 1
                if blk.get("index") != expected_idx:
                    issues.append({"block": idx, "issue": "INDEX_MISMATCH", "expected": expected_idx, "actual": blk.get("index")})
                if idx > 0:
                    prev_hash = self.hash(self.chain[idx - 1])
                    if blk.get("previous_hash") != prev_hash:
                        issues.append({"block": expected_idx, "issue": "BROKEN_PREV_HASH", "expected": prev_hash, "actual": blk.get("previous_hash")})
            return {
                "valid": len(issues) == 0,
                "blocks": len(self.chain),
                "issues": issues,
                "ledger_type": "LOCAL_SHA256_HASH_LINKED_AUDIT_LOG",
            }

    def verify_event(self, event_data: dict[str, Any], stored_hash: str) -> bool:
        """Recompute hash and check membership in ledger."""
        event_string = json.dumps(event_data, sort_keys=True, default=str)
        recomputed_hash = hashlib.sha256(event_string.encode("utf-8")).hexdigest()
        is_valid = recomputed_hash == stored_hash
        exists = any(block.get("data") == stored_hash for block in self.chain)
        return bool(is_valid and exists)


# Global instance
blockchain_sys = SimpleBlockchain()
