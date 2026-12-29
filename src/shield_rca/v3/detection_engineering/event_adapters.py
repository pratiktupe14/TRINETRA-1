"""Read-only Security Event Normalization Adapters (Phase 9.3.1 Section 09).

Bounded streaming adapters for LogHub (Windows, Linux, OpenSSH, Apache, OpenStack,
HDFS, Hadoop, BGL), LANL (auth, proc, dns, flows), authorized JSON/CSV exports, and
benign synthetic events. NEVER fabricates missing Windows EventIDs or process hashes;
preserves explicit `missing_fields` and redacts sensitive secrets/emails.
"""

from __future__ import annotations

import csv
import gzip
import json
import re
from pathlib import Path
from typing import Any

from shield_rca.v3.detection_engineering.models import ReplayEvent

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SECRET_KEY_RE = re.compile(r"(password|passwd|secret|token|apikey|api_key)\s*[:=]\s*\S+", re.I)

OPENSSH_RE = re.compile(r"^(\w{3}\s+\d+\s+\d{2}:\d{2}:\d{2})\s+(\S+)\s+sshd\[(\d+)\]:\s*(.*)$")
LINUX_RE = re.compile(r"^(\w{3}\s+\d+\s+\d{2}:\d{2}:\d{2})\s+(\S+)\s+([^\[:]+)(?:\[(\d+)\])?:\s*(.*)$")
APACHE_RE = re.compile(r"^\[([^\]]+)\]\s+\[([^\]]+)\]\s*(.*)$")
WIN_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}),\s+(\S+)\s+(\S+)\s+(.*)$")


def redact_sensitive(text: str) -> str:
    s = SECRET_KEY_RE.sub(r"\1=[REDACTED]", text)
    return EMAIL_RE.sub("[EMAIL_REDACTED]", s)


def normalize_loghub_line(source: str, line: str, idx: int) -> ReplayEvent | None:
    line = line.strip()
    if not line:
        return None
    clean = redact_sensitive(line)
    if source == "loghub_openssh":
        m = OPENSSH_RE.match(clean)
        if not m:
            return None
        ts, host, pid, msg = m.groups()
        return ReplayEvent(
            event_id=f"ssh_{idx}", timestamp=ts, source_type="syslog_auth",
            product="linux", category="authentication", service="sshd", host=host,
            split_bucket="UNLABELED_DATASET",
            fields={"ProcessId": pid, "Message": msg, "Service": "sshd"},
            missing_fields=["CommandLine", "ParentImage", "User", "SourceIp"] if "from " not in msg else ["CommandLine", "ParentImage"],
        )
    if source == "loghub_linux":
        m = LINUX_RE.match(clean)
        if not m:
            return None
        ts, host, svc, pid, msg = m.groups()
        return ReplayEvent(
            event_id=f"lnx_{idx}", timestamp=ts, source_type="syslog",
            product="linux", category="system", service=svc.strip(), host=host,
            split_bucket="UNLABELED_DATASET",
            fields={"Service": svc.strip(), "ProcessId": pid or "", "Message": msg},
            missing_fields=["CommandLine", "Image", "ParentImage"],
        )
    if source == "loghub_apache":
        m = APACHE_RE.match(clean)
        if not m:
            return None
        ts, lvl, msg = m.groups()
        return ReplayEvent(
            event_id=f"apa_{idx}", timestamp=ts, source_type="webserver",
            product="apache", category="webserver", service="httpd", host="apache-loghub",
            split_bucket="UNLABELED_DATASET",
            fields={"Level": lvl, "Message": msg},
            missing_fields=["ClientIp", "HttpMethod", "Uri", "StatusCode"],
        )
    if source == "loghub_windows":
        m = WIN_RE.match(clean)
        if not m:
            return None
        ts, lvl, comp, msg = m.groups()
        return ReplayEvent(
            event_id=f"win_{idx}", timestamp=ts, source_type="cbs_component_log",
            product="windows", category="system_log", service=comp, host="win-loghub",
            split_bucket="UNLABELED_DATASET",
            fields={"Level": lvl, "Component": comp, "Message": msg},
            missing_fields=["EventID", "Image", "CommandLine", "ParentImage", "User"],
        )
    # Generic structured line for OpenStack / HDFS / Hadoop / BGL
    return ReplayEvent(
        event_id=f"{source}_{idx}", timestamp="", source_type="system_log",
        product=source.replace("loghub_", ""), category="application", service=source, host=source,
        split_bucket="UNLABELED_DATASET",
        fields={"Message": clean[:500]},
        missing_fields=["Timestamp_ISO", "Image", "CommandLine", "EventID"],
    )


def load_loghub_sample(dataset_root: Path, source: str, max_lines: int = 200) -> list[ReplayEvent]:
    mapping = {
        "loghub_windows": "03_system_intelligence/loghub_windows/Windows_2k.txt",
        "loghub_linux": "03_system_intelligence/loghub_linux/Linux_2k.txt",
        "loghub_openssh": "03_system_intelligence/loghub_openssh/OpenSSH_2k.log.txt",
        "loghub_apache": "03_system_intelligence/loghub_apache/Apache_2k.txt",
        "loghub_openstack": "03_system_intelligence/loghub_openstack/OpenStack_2k.log.txt",
        "loghub_hdfs": "03_system_intelligence/loghub_hdfs/HDFS_2k.log.txt",
        "loghub_hadoop": "03_system_intelligence/loghub_hadoop/Hadoop_2k.log.txt",
        "loghub_bgl": "03_system_intelligence/loghub_bgl/BGL_2k.log.txt",
    }
    rel = mapping.get(source)
    if not rel:
        return []
    path = dataset_root / rel
    if not path.exists():
        return []
    events: list[ReplayEvent] = []
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f):
            if len(events) >= max_lines:
                break
            ev = normalize_loghub_line(source, line, i + 1)
            if ev:
                events.append(ev)
    return events


def load_lanl_bounded_sample(dataset_root: Path, stream: str, max_lines: int = 200) -> list[ReplayEvent]:
    """Bounded streaming reader for LANL .txt.gz (NEVER loads multi-GB archives into RAM)."""
    mapping = {
        "auth": "02_identity_security/lanl/authentication/auth.txt.gz",
        "proc": "02_identity_security/lanl/processes/proc.txt.gz",
        "dns": "02_identity_security/lanl/dns/dns.txt.gz",
        "flows": "02_identity_security/lanl/network_flows/flows.txt.gz",
    }
    rel = mapping.get(stream)
    if not rel:
        return []
    path = dataset_root / rel
    if not path.exists():
        return []
    events: list[ReplayEvent] = []
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f):
            if len(events) >= max_lines:
                break
            parts = line.strip().split(",")
            if stream == "auth" and len(parts) >= 9:
                events.append(ReplayEvent(
                    event_id=f"lanl_auth_{i+1}", timestamp=f"t+{parts[0]}s", source_type="lanl_auth",
                    product="windows", category="authentication", service="lanl_auth", host=parts[4],
                    split_bucket="UNLABELED_DATASET",
                    fields={"SourceUser": parts[1], "DestUser": parts[2], "SourceComputer": parts[3], "DestComputer": parts[4], "AuthType": parts[5], "LogonType": parts[6], "Orientation": parts[7], "Status": parts[8]},
                    missing_fields=["CommandLine", "Image", "EventID", "AbsoluteTimestamp"],
                ))
            elif stream == "proc" and len(parts) >= 5:
                events.append(ReplayEvent(
                    event_id=f"lanl_proc_{i+1}", timestamp=f"t+{parts[0]}s", source_type="lanl_proc",
                    product="windows", category="process_creation", service="lanl_proc", host=parts[2],
                    split_bucket="UNLABELED_DATASET",
                    fields={"User": parts[1], "Computer": parts[2], "ProcessName": parts[3], "StartEnd": parts[4]},
                    missing_fields=["CommandLine", "ParentImage", "Hashes", "OriginalFileName", "AbsoluteTimestamp"],
                ))
            elif stream == "dns" and len(parts) >= 3:
                events.append(ReplayEvent(
                    event_id=f"lanl_dns_{i+1}", timestamp=f"t+{parts[0]}s", source_type="lanl_dns",
                    product="network", category="dns_query", service="lanl_dns", host=parts[1],
                    split_bucket="UNLABELED_DATASET",
                    fields={"SourceComputer": parts[1], "ResolvedComputer": parts[2]},
                    missing_fields=["QueryName_FQDN", "RecordType", "AnswerIp", "AbsoluteTimestamp"],
                ))
            elif stream == "flows" and len(parts) >= 9:
                events.append(ReplayEvent(
                    event_id=f"lanl_flow_{i+1}", timestamp=f"t+{parts[0]}s", source_type="lanl_flow",
                    product="network", category="network_connection", service="lanl_flows", host=parts[2],
                    split_bucket="UNLABELED_DATASET",
                    fields={"Duration": parts[1], "SourceComputer": parts[2], "SourcePort": parts[3], "DestComputer": parts[4], "DestPort": parts[5], "Protocol": parts[6], "PacketCount": parts[7], "ByteCount": parts[8]},
                    missing_fields=["Image", "CommandLine", "AbsoluteTimestamp"],
                ))
    return events


def load_json_export(json_text: str, *, max_events: int = 500) -> list[ReplayEvent]:
    """Authorized JSON event export adapter with sensitive redaction."""
    raw = json.loads(json_text)
    rows = raw if isinstance(raw, list) else [raw]
    out: list[ReplayEvent] = []
    for i, r in enumerate(rows[:max_events]):
        if not isinstance(r, dict):
            continue
        fields = {str(k): (redact_sensitive(v) if isinstance(v, str) else v) for k, v in r.items() if k != "event_id"}
        out.append(ReplayEvent(
            event_id=str(r.get("event_id") or f"json_{i+1}"),
            timestamp=str(r.get("timestamp") or ""),
            source_type=str(r.get("source_type") or "authorized_json"),
            product=str(r.get("product") or "windows"),
            category=str(r.get("category") or "process_creation"),
            host=str(r.get("host") or "unknown"),
            split_bucket="AUTHORIZED_LABELED_DATASET" if "is_malicious" in r else "UNLABELED_DATASET",
            is_malicious_label=bool(r["is_malicious"]) if "is_malicious" in r else None,
            fields=fields,
        ))
    return out


def load_csv_export(csv_text: str, *, max_events: int = 500) -> list[ReplayEvent]:
    """Authorized CSV event export adapter with sensitive redaction."""
    out: list[ReplayEvent] = []
    reader = csv.DictReader(csv_text.splitlines())
    for i, r in enumerate(reader):
        if i >= max_events:
            break
        fields = {str(k): redact_sensitive(str(v)) for k, v in r.items() if v is not None and v != ""}
        out.append(ReplayEvent(
            event_id=str(r.get("event_id") or f"csv_{i+1}"),
            timestamp=str(r.get("timestamp") or ""),
            source_type="authorized_csv",
            product=str(r.get("product") or "windows"),
            category=str(r.get("category") or "process_creation"),
            host=str(r.get("host") or "unknown"),
            split_bucket="UNLABELED_DATASET",
            fields=fields,
        ))
    return out


def get_adapter_compatibility_matrix(dataset_root: Path) -> list[dict[str, Any]]:
    checks = [
        ("loghub_windows", "03_system_intelligence/loghub_windows/Windows_2k.txt", "windows", "system_log", "Timestamp, Level, Component, Message", "EventID, Image, CommandLine, ParentImage, User", "No (CBS log, not Sysmon)", "UNLABELED", "Low (schema gap for process_creation rules)"),
        ("loghub_linux", "03_system_intelligence/loghub_linux/Linux_2k.txt", "linux", "system", "Timestamp, Host, Service, ProcessId, Message", "CommandLine, Image, ParentImage", "Partial (syslog)", "UNLABELED", "Medium (syslog keyword rules)"),
        ("loghub_openssh", "03_system_intelligence/loghub_openssh/OpenSSH_2k.log.txt", "linux", "authentication", "Timestamp, Host, ProcessId, Message", "CommandLine, ParentImage, SourceIp(some)", "Partial (sshd)", "UNLABELED", "Medium (SSH auth rules)"),
        ("loghub_apache", "03_system_intelligence/loghub_apache/Apache_2k.txt", "apache", "webserver", "Timestamp, Level, Message", "ClientIp, HttpMethod, Uri, StatusCode", "Partial (error log)", "UNLABELED", "Low-Medium"),
        ("loghub_openstack", "03_system_intelligence/loghub_openstack/OpenStack_2k.log.txt", "openstack", "application", "Message", "Timestamp_ISO, User, Action", "Limited", "UNLABELED", "Low"),
        ("loghub_hdfs", "03_system_intelligence/loghub_hdfs/HDFS_2k.log.txt", "hdfs", "application", "Message", "Timestamp_ISO, BlockId_parsed", "Limited", "UNLABELED", "Low"),
        ("loghub_hadoop", "03_system_intelligence/loghub_hadoop/Hadoop_2k.log.txt", "hadoop", "application", "Message", "Timestamp_ISO, JobId", "Limited", "UNLABELED", "Low"),
        ("loghub_bgl", "03_system_intelligence/loghub_bgl/BGL_2k.log.txt", "bgl", "application", "Message", "Timestamp_ISO, Node", "Limited", "UNLABELED", "Low"),
        ("lanl_auth", "02_identity_security/lanl/authentication/auth.txt.gz", "windows", "authentication", "RelativeTime, SourceUser, DestUser, SourceComputer, DestComputer, AuthType, LogonType, Orientation, Status", "EventID, CommandLine, AbsoluteTimestamp", "Partial", "SEPARATE_REDTEAM_FILE", "Medium (bounded streaming only)"),
        ("lanl_proc", "02_identity_security/lanl/processes/proc.txt.gz", "windows", "process_creation", "RelativeTime, User, Computer, ProcessName, StartEnd", "CommandLine, ParentImage, Hashes, AbsoluteTimestamp", "Partial (Image missing full path)", "UNLABELED", "Low-Medium (INSUFFICIENT_FIELDS on CommandLine rules)"),
        ("lanl_dns", "02_identity_security/lanl/dns/dns.txt.gz", "network", "dns_query", "RelativeTime, SourceComputer, ResolvedComputer", "QueryName_FQDN, RecordType, AnswerIp", "Limited", "UNLABELED", "Low"),
        ("lanl_flows", "02_identity_security/lanl/network_flows/flows.txt.gz", "network", "network_connection", "RelativeTime, Duration, SourceComputer, SourcePort, DestComputer, DestPort, Protocol, PacketCount, ByteCount", "Image, CommandLine, AbsoluteTimestamp", "Partial", "UNLABELED", "Medium (flow metadata only)"),
        ("authorized_json", "runtime_api_payload", "multi", "configurable", "All caller-supplied fields (redacted)", "Caller-dependent", "Yes", "OPTIONAL_CALLER_LABEL", "High (when required fields present)"),
        ("authorized_csv", "runtime_api_payload", "multi", "configurable", "All CSV columns (redacted)", "Caller-dependent", "Yes", "UNLABELED", "Medium-High"),
        ("benign_synthetic", "in_memory_fixture", "windows/linux", "process_creation", "Image, OriginalFileName, CommandLine, ParentImage, User", "None for supported subset", "Yes", "INDEPENDENT_SYNTHETIC_LABEL", "High (fixture validation only)"),
    ]
    out = []
    for src, rel, prod, cat, norm, miss, ts_ok, lbl, compat in checks:
        avail = True if rel in ("runtime_api_payload", "in_memory_fixture") else (dataset_root / rel).exists()
        out.append({
            "dataset": src, "path": rel, "available": avail, "product": prod, "category": cat,
            "normalized_fields": norm, "missing_fields": miss, "timestamp_compatible": ts_ok,
            "label_availability": lbl, "rule_compatibility": compat,
        })
    return out
