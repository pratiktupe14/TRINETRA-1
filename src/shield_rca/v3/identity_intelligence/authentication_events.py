"""Bounded streaming authentication & system log loaders (Phase 9.6 Task 5 & 23).

Never loads the ~7 GB compressed LANL auth.txt.gz into RAM!
Zero credential persistence, zero fabricated wallclock dates or geographic fields.
"""

from __future__ import annotations

import gzip
import hashlib
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any

from shield_rca.v3.identity_intelligence.models import AuthEventRecord, AuthOutcome, IdentityClass
from shield_rca.v3.identity_intelligence.privacy import pseudonymize_identity

SSH_ACCEPT_RX = re.compile(r"Accepted\s+(\S+)\s+for\s+(?:invalid user\s+)?(\S+)\s+from\s+(\S+)", re.I)
SSH_FAIL_RX = re.compile(r"Failed\s+(\S+)\s+for\s+(?:invalid user\s+)?(\S+)\s+from\s+(\S+)", re.I)
PAM_FAIL_RX = re.compile(r"authentication failure.*(?:rhost=(\S+))?.*(?:user=(\S+))?", re.I)


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _ev_id(ns: str, ts: Any, ident: str, src: Any, dst: Any, out: str, idx: int) -> str:
    return "iev_" + hashlib.sha256(f"{ns}|{ts}|{ident}|{src}|{dst}|{out}|{idx}".encode("utf-8")).hexdigest()[:14]


def _classify_lanl_user(raw_user: str) -> str:
    u = str(raw_user or "").split("@")[0]
    if u.endswith("$"):
        return IdentityClass.MACHINE_ACCOUNT.value
    if u.upper() in {"SYSTEM", "LOCAL SERVICE", "NETWORK SERVICE", "ANONYMOUS LOGON"}:
        return IdentityClass.SYSTEM_ACCOUNT.value
    if u.upper().startswith("U"):
        return IdentityClass.OBSERVED_IDENTITY.value
    return IdentityClass.UNKNOWN.value


def stream_lanl_auth(dataset_root: Path, *, max_lines: int = 10_000, authorization_ref: str = "") -> dict[str, Any]:
    """Bounded stream of LANL auth.txt.gz (9 CSV cols, relative timestamps)."""
    t0 = time.perf_counter()
    path = dataset_root / "02_identity_security/lanl/authentication/auth.txt.gz"
    if not path.exists():
        return {"status": "MISSING", "events": [], "stats": {"lines_read": 0}}

    ns = "lanl_unified"
    ing = _now_iso()
    seen: set[str] = set()
    events: list[AuthEventRecord] = []
    class_map: dict[str, str] = {}
    outcomes: Counter[str] = Counter()
    dups = 0
    ooo = 0
    rejected = 0
    prev_ts: float | None = None
    cap = max(1, min(int(max_lines), 100_000))
    parse_t0 = time.perf_counter()

    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
        for idx, line in enumerate(fh):
            if idx >= cap:
                break
            parts = line.strip().split(",")
            if len(parts) < 9:
                rejected += 1
                continue
            try:
                rel_ts = float(parts[0])
            except ValueError:
                rejected += 1
                continue
            raw_src_user = parts[1]
            raw_src_comp = parts[3]
            raw_dst_comp = parts[4]
            auth_type = parts[5].strip() or "UNKNOWN"
            logon_type = parts[6].strip() or "UNKNOWN"
            raw_out = parts[8].strip().lower()
            if raw_out == "success":
                outcome = AuthOutcome.SUCCESS.value
            elif raw_out == "fail":
                outcome = AuthOutcome.FAILURE.value
            else:
                outcome = AuthOutcome.UNKNOWN.value

            ident = pseudonymize_identity(raw_src_user, namespace=ns, prefix="usr")
            src_d = pseudonymize_identity(raw_src_comp, namespace=ns, prefix="dev") if raw_src_comp and raw_src_comp != "?" else None
            dst_d = pseudonymize_identity(raw_dst_comp, namespace=ns, prefix="dev") if raw_dst_comp and raw_dst_comp != "?" else None
            class_map.setdefault(ident, _classify_lanl_user(raw_src_user))

            # Phase 9.7 Task 2 reconciliation: hash ALL 9 source columns so legitimate distinct
            # same-second events (differing on dst_user, logon_type, or auth_orientation) are preserved!
            sig = hashlib.sha256("|".join(parts[:9]).encode("utf-8", errors="replace")).hexdigest()
            if sig in seen:
                dups += 1
                continue
            seen.add(sig)

            if prev_ts is not None and rel_ts < prev_ts:
                ooo += 1
            prev_ts = rel_ts if prev_ts is None else max(prev_ts, rel_ts)

            missing = ["event_timestamp_iso", "session_ref", "mfa_status", "geo_location"]
            if src_d is None:
                missing.append("src_device_id")
            if dst_d is None:
                missing.append("dst_device_id")

            outcomes[outcome] += 1
            # Store bounded sample of normalized records (<= 5000) to protect 16GB RAM; aggregate counts stay exact!
            if len(events) < 2500:
                events.append(AuthEventRecord(
                    event_id=_ev_id(ns, rel_ts, ident, src_d, dst_d, outcome, idx),
                    source_namespace=ns,
                    source_version="lanl-unified-v1",
                    relative_timestamp_s=rel_ts,
                    ingestion_timestamp=ing,
                    identity_id=ident,
                    src_device_id=src_d,
                    dst_device_id=dst_d,
                    auth_category=auth_type[:32],
                    logon_category=logon_type[:32],
                    outcome=outcome,
                    provenance="lanl_auth.txt.gz",
                    authorization_ref=authorization_ref,
                    data_quality="OBSERVED_RELATIVE_TIME",
                    missing_fields=missing,
                ))

    parse_ms = round((time.perf_counter() - parse_t0) * 1000.0, 2)
    accepted = sum(outcomes.values())
    total_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "status": "OK",
        "source_id": "lanl_auth",
        "namespace": ns,
        "events_sample": events,
        "class_map": class_map,
        "outcomes": dict(outcomes),
        "stats": {
            "lines_read": min(cap, accepted + dups + rejected),
            "accepted": accepted,
            "rejected": rejected,
            "duplicates_ignored": dups,
            "out_of_order": ooo,
            "unique_identities": len(class_map),
            "parse_ms": parse_ms,
            "elapsed_ms": total_ms,
            "throughput_rps": round(accepted / max(total_ms / 1000.0, 0.001), 1),
        },
    }


def stream_lanl_redteam_labels(dataset_root: Path, *, max_lines: int = 1000) -> dict[str, Any]:
    """Positive-only ground truth from LANL redteam.txt.gz (never infer negatives!)."""
    path = dataset_root / "02_identity_security/lanl/redteam_labels/redteam.txt.gz"
    if not path.exists():
        return {"status": "MISSING", "count": 0, "identities": []}
    ns = "lanl_unified"
    idents: set[str] = set()
    cnt = 0
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
        for idx, line in enumerate(fh):
            if idx >= max_lines:
                break
            parts = line.strip().split(",")
            if len(parts) < 4:
                continue
            cnt += 1
            idents.add(pseudonymize_identity(parts[1], namespace=ns, prefix="usr"))
    return {
        "status": "OK",
        "positive_records": cnt,
        "unique_positive_identities": len(idents),
        "note": "Positive-only ground truth; unlabelled LANL events are NOT verified benign.",
    }


def parse_loghub_openssh(dataset_root: Path, *, max_lines: int = 2000) -> dict[str, Any]:
    t0 = time.perf_counter()
    path = dataset_root / "03_system_intelligence/loghub_openssh/OpenSSH_2k.log.txt"
    if not path.exists():
        return {"status": "MISSING", "events": [], "stats": {}}
    ns = "loghub_openssh"
    ing = _now_iso()
    events: list[AuthEventRecord] = []
    outcomes: Counter[str] = Counter()
    lines_read = 0
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for idx, line in enumerate(fh):
            if idx >= max_lines:
                break
            lines_read += 1
            m_acc = SSH_ACCEPT_RX.search(line)
            m_fail = SSH_FAIL_RX.search(line)
            if m_acc:
                meth, user, rhost = m_acc.groups()
                out = AuthOutcome.SUCCESS.value
            elif m_fail:
                meth, user, rhost = m_fail.groups()
                out = AuthOutcome.FAILURE.value
            else:
                continue
            ident = pseudonymize_identity(user, namespace=ns, prefix="ssh")
            dev = pseudonymize_identity(rhost, namespace=ns, prefix="rhost")
            outcomes[out] += 1
            events.append(AuthEventRecord(
                event_id=_ev_id(ns, idx, ident, dev, None, out, idx),
                source_namespace=ns,
                source_version="openssh-2k",
                ingestion_timestamp=ing,
                identity_id=ident,
                src_device_id=dev,
                auth_category=f"SSH_{meth.upper()}"[:32],
                logon_category="REMOTE_SSH",
                outcome=out,
                provenance="OpenSSH_2k.log.txt",
                data_quality="SYSLOG_NO_YEAR",
                missing_fields=["event_timestamp_iso", "session_ref", "dst_device_id", "mfa_status"],
            ))
    return {
        "status": "OK",
        "source_id": "loghub_openssh",
        "events": events,
        "outcomes": dict(outcomes),
        "stats": {"lines_read": lines_read, "parsed_auth_events": len(events), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
    }


def parse_loghub_linux(dataset_root: Path, *, max_lines: int = 2000) -> dict[str, Any]:
    path = dataset_root / "03_system_intelligence/loghub_linux/Linux_2k.txt"
    if not path.exists():
        return {"status": "MISSING", "events": [], "stats": {}}
    ns = "loghub_linux"
    ing = _now_iso()
    events: list[AuthEventRecord] = []
    lines_read = 0
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for idx, line in enumerate(fh):
            if idx >= max_lines:
                break
            lines_read += 1
            if "authentication failure" not in line.lower():
                continue
            m = PAM_FAIL_RX.search(line)
            rhost = m.group(1) if (m and m.group(1)) else "unknown"
            user = m.group(2) if (m and m.group(2)) else "unknown"
            ident = pseudonymize_identity(user, namespace=ns, prefix="lnx")
            dev = pseudonymize_identity(rhost, namespace=ns, prefix="rhost")
            events.append(AuthEventRecord(
                event_id=_ev_id(ns, idx, ident, dev, None, AuthOutcome.FAILURE.value, idx),
                source_namespace=ns,
                source_version="linux-2k",
                ingestion_timestamp=ing,
                identity_id=ident,
                src_device_id=dev,
                auth_category="PAM_UNIX",
                logon_category="LOCAL_OR_REMOTE",
                outcome=AuthOutcome.FAILURE.value,
                provenance="Linux_2k.txt",
                data_quality="SYSLOG_NO_YEAR",
                missing_fields=["event_timestamp_iso", "session_ref", "mfa_status"],
            ))
    return {"status": "OK", "source_id": "loghub_linux", "events": events, "stats": {"lines_read": lines_read, "parsed_auth_failures": len(events)}}


def generate_synthetic_identity_fixture() -> dict[str, Any]:
    """Controlled synthetic identities for account health, privileged review & MFA testing."""
    ns = "synthetic_fixture"
    identities = [
        {"raw": "syn_alice", "class": IdentityClass.HUMAN_USER.value, "role": "ANALYST", "mfa": "VERIFIED_ENABLED", "owner": True, "dormant": False, "sod_conflict": False, "overdue": False},
        {"raw": "syn_svc_backup", "class": IdentityClass.SERVICE_ACCOUNT.value, "role": "BACKUP_SERVICE", "mfa": "EXEMPT", "owner": True, "dormant": False, "sod_conflict": False, "overdue": True},
        {"raw": "syn_priv_admin", "class": IdentityClass.HUMAN_USER.value, "role": "PRIVILEGED_ADMIN", "mfa": "VERIFIED_DISABLED", "owner": False, "dormant": True, "sod_conflict": True, "overdue": True},
        {"raw": "syn_managed_app", "class": IdentityClass.MANAGED_IDENTITY.value, "role": "READONLY_API", "mfa": "POLICY_REQUIRED", "owner": True, "dormant": False, "sod_conflict": False, "overdue": False},
    ]
    out = []
    for item in identities:
        out.append({**item, "identity_id": pseudonymize_identity(item["raw"], namespace=ns, prefix="syn"), "source_namespace": ns})
    return {"namespace": ns, "items": out}
