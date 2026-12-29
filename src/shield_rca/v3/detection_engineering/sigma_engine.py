"""SigmaHQ YAML parser, pySigma 1.5.1 validator & strict boolean evaluator (Phase 9.3.1).

Implements explicit 6-state evaluation (`MATCH`, `NO_MATCH`, `NOT_EVALUATED`,
`INSUFFICIENT_FIELDS`, `UNSUPPORTED`, `ERROR`) using a recursive-descent boolean
condition parser. Parser errors and missing fields NEVER silently return NO_MATCH.
NEVER executes helper scripts (.sh/.py) inside the SigmaHQ folder.
"""

from __future__ import annotations

import fnmatch
import hashlib
import re
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

try:
    import sigma
    from sigma.rule import SigmaRule
    PYSIGMA_AVAILABLE = True
    PYSIGMA_VERSION = getattr(sigma, "__version__", "1.5.1")
except Exception:
    SigmaRule = None
    PYSIGMA_AVAILABLE = False
    PYSIGMA_VERSION = "unavailable"

from shield_rca.v3.detection_engineering.models import EvalStatus, RuleFormat, normalize_severity

ATTACK_TECH_RE = re.compile(r"^attack\.(t\d{4}(?:\.\d{3})?)$", re.I)
ATTACK_TACTIC_NAMES = {
    "reconnaissance", "resource_development", "initial_access", "execution",
    "persistence", "privilege_escalation", "defense_evasion", "credential_access",
    "discovery", "lateral_movement", "collection", "command_and_control",
    "exfiltration", "impact",
}

SUPPORTED_MODIFIERS = {"contains", "startswith", "endswith", "all", "re", "cidr"}
TOKEN_RE = re.compile(
    r"\(|\)|all\s+of\s+them|1\s+of\s+them|all\s+of\s+[A-Za-z0-9_*]+|1\s+of\s+[A-Za-z0-9_*]+|\band\b|\bor\b|\bnot\b|[A-Za-z_][A-Za-z0-9_*]*",
    re.I,
)


def find_sigma_root(dataset_root: Path) -> Path | None:
    candidates = [
        dataset_root / "07_detection_rules" / "sigma" / "sigma-master" / "sigma-master",
        dataset_root / "07_detection_rules" / "sigma" / "sigma-master",
        dataset_root / "07_detection_rules" / "sigma",
    ]
    for c in candidates:
        if c.exists() and (c / "rules").is_dir():
            return c
    return None


def classify_sigma_support(doc: dict[str, Any]) -> tuple[bool, str]:
    """Check whether a Sigma rule uses strictly supported boolean subset semantics."""
    det = doc.get("detection")
    if not isinstance(det, dict):
        return False, "Missing or non-dict detection block"
    if "timeframe" in det:
        return False, "Aggregation timeframe not supported in stateless evaluator"
    cond = str(det.get("condition") or "").strip()
    if not cond:
        return False, "Empty condition"
    if "|" in cond:
        return False, "Piped aggregation expression not supported"
    if re.search(r"\bnear\b", cond, re.I):
        return False, "Temporal 'near' operator not supported"
    # Check modifiers used in selections
    for k, v in det.items():
        if k == "condition":
            continue
        items = [v] if isinstance(v, dict) else (v if isinstance(v, list) else [])
        for it in items:
            if not isinstance(it, dict):
                return False, f"Keyword/list detection in '{k}' not supported"
            for rk in it.keys():
                mods = [m.lower() for m in str(rk).split("|")[1:]]
                unsup = [m for m in mods if m not in SUPPORTED_MODIFIERS]
                if unsup:
                    return False, f"Unsupported modifier(s): {','.join(sorted(set(unsup)))}"
    return True, "SUPPORTED_BOOLEAN_SUBSET"


def validate_sigma_yaml(yaml_text: str) -> dict[str, Any]:
    """Validate a single Sigma YAML rule using yaml.safe_load + pySigma AST parser."""
    try:
        doc = yaml.safe_load(yaml_text)
    except Exception as exc:
        return {"valid": False, "engine": "pyyaml", "error": f"YAML parse error: {exc}"}
    if not isinstance(doc, dict) or "detection" not in doc or "title" not in doc:
        return {"valid": False, "engine": "schema", "error": "Missing required Sigma keys (title, detection)."}
    sup_ok, sup_reason = classify_sigma_support(doc)
    if PYSIGMA_AVAILABLE and SigmaRule is not None:
        try:
            rule = SigmaRule.from_dict(doc)
            return {
                "valid": True,
                "engine": f"pySigma-{PYSIGMA_VERSION}",
                "title": rule.title,
                "rule_id": str(rule.id) if rule.id else None,
                "level": rule.level.name if rule.level else "UNKNOWN",
                "evaluator_supported": sup_ok,
                "support_reason": sup_reason,
                "logsource": {
                    "product": rule.logsource.product,
                    "category": rule.logsource.category,
                    "service": rule.logsource.service,
                },
            }
        except Exception as exc:
            return {"valid": False, "engine": f"pySigma-{PYSIGMA_VERSION}", "error": str(exc)[:300]}
    return {"valid": True, "engine": "pyyaml-only", "title": doc.get("title"), "evaluator_supported": sup_ok, "support_reason": sup_reason}


def ingest_sigma_tree(sigma_root: Path, *, max_ast_validate: int = 3500) -> dict[str, Any]:
    """Parse & AST-validate ALL SigmaHQ rule folders read-only via pySigma."""
    rule_dirs = [
        ("rules", False),
        ("rules-emerging-threats", False),
        ("rules-threat-hunting", False),
        ("rules-compliance", False),
        ("rules-placeholder", False),
        ("deprecated", True),
    ]
    records: list[dict[str, Any]] = []
    attack_links: list[tuple[str, str, str, str]] = []
    id_counts: Counter[str] = Counter()
    parsed_files = 0
    ast_ok = 0
    ast_fail = 0
    parse_errors = 0
    supported_cnt = 0

    for folder, is_dep in rule_dirs:
        dpath = sigma_root / folder
        if not dpath.is_dir():
            continue
        for yp in sorted(dpath.rglob("*.yml")):
            rel = yp.relative_to(sigma_root).as_posix()
            try:
                raw = yp.read_text(encoding="utf-8", errors="replace")
                doc = yaml.safe_load(raw)
            except Exception:
                parse_errors += 1
                continue
            if not isinstance(doc, dict) or "detection" not in doc:
                continue
            parsed_files += 1
            rid = str(doc.get("id") or hashlib.sha256(rel.encode()).hexdigest()[:36])
            id_counts[rid] += 1
            ls = doc.get("logsource") if isinstance(doc.get("logsource"), dict) else {}
            prod = str(ls.get("product") or "")
            cat = str(ls.get("category") or "")
            svc = str(ls.get("service") or "")
            tags = [str(t) for t in (doc.get("tags") or []) if isinstance(t, str)]
            techs = sorted({ATTACK_TECH_RE.match(t.strip()).group(1).upper() for t in tags if ATTACK_TECH_RE.match(t.strip())})
            tacs = sorted({t.split(".", 1)[1].lower() for t in tags if t.lower().startswith("attack.") and t.split(".", 1)[1].lower() in ATTACK_TACTIC_NAMES})
            os_targets = [prod] if prod in {"windows", "linux", "macos"} else []
            sup_ok, sup_reason = classify_sigma_support(doc)
            if sup_ok and not is_dep:
                supported_cnt += 1

            compile_status = "YAML_PARSED"
            if PYSIGMA_AVAILABLE and SigmaRule is not None and (ast_ok + ast_fail) < max_ast_validate:
                try:
                    SigmaRule.from_dict(doc)
                    ast_ok += 1
                    compile_status = "PYSIGMA_VALIDATED"
                except Exception:
                    ast_fail += 1
                    compile_status = "PYSIGMA_WARN"

            # Extract referenced field names for schema compatibility tracking
            det = doc.get("detection") if isinstance(doc.get("detection"), dict) else {}
            req_fields: set[str] = set()
            for dk, dv in det.items():
                if dk in {"condition", "timeframe"}:
                    continue
                items = [dv] if isinstance(dv, dict) else (dv if isinstance(dv, list) else [])
                for it in items:
                    if isinstance(it, dict):
                        for rk in it.keys():
                            req_fields.add(str(rk).split("|", 1)[0])

            uid = f"sigma:{hashlib.sha256((folder + ':' + rel).encode()).hexdigest()[:16]}"
            records.append({
                "rule_uid": uid,
                "source_id": "sigma_hq",
                "rule_id": rid,
                "title": str(doc.get("title") or yp.stem)[:240],
                "rule_format": RuleFormat.SIGMA_YAML.value,
                "severity": normalize_severity(doc.get("level")).value,
                "status": str(doc.get("status") or ("deprecated" if is_dep else "unknown")),
                "os_targets": os_targets,
                "logsource_product": prod,
                "logsource_category": cat,
                "logsource_service": svc,
                "attack_techniques": techs,
                "attack_tactics": tacs,
                "tags": tags[:25],
                "folder_bucket": folder,
                "relative_path": rel,
                "license": "DRL 1.1",
                "is_duplicate": False,
                "is_deprecated": is_dep,
                "has_sequence_logic": False,
                "action_suppressed_count": 0,
                "compile_status": compile_status,
                "raw_snippet": raw[:8000],
                "metadata_json": {
                    "author": str(doc.get("author") or ""),
                    "date": str(doc.get("date") or ""),
                    "modified": str(doc.get("modified") or ""),
                    "references_count": len(doc.get("references") or []),
                    "evaluator_supported": sup_ok,
                    "support_reason": sup_reason,
                    "required_fields": sorted(req_fields)[:30],
                    "raw_truncated": len(raw) > 8000,
                    "approval_state": "DEPRECATED" if is_dep else "APPROVED_OFFLINE_ONLY",
                },
            })
            for t in techs:
                attack_links.append((uid, t, "sigma_hq", RuleFormat.SIGMA_YAML.value))

    dup_ids = {k for k, v in id_counts.items() if v > 1}
    for r in records:
        if r["rule_id"] in dup_ids:
            r["is_duplicate"] = True

    return {
        "records": records,
        "attack_links": attack_links,
        "stats": {
            "parsed_files": parsed_files,
            "unique_ids": len(id_counts),
            "duplicate_ids": len(dup_ids),
            "parse_errors": parse_errors,
            "pysigma_ast_validated": ast_ok,
            "pysigma_ast_warnings": ast_fail,
            "supported_boolean_rules": supported_cnt,
            "pysigma_version": PYSIGMA_VERSION,
        },
    }


def _match_value_pattern(field_val: Any, pattern: Any, modifier: str) -> bool:
    if pattern is None:
        return field_val is None
    if field_val is None:
        return False
    f_str = str(field_val)
    p_str = str(pattern)
    if modifier == "cidr":
        import ipaddress
        try:
            return ipaddress.ip_address(f_str.strip()) in ipaddress.ip_network(p_str.strip(), strict=False)
        except ValueError:
            return False
    if modifier == "re":
        try:
            return re.search(p_str, f_str, re.I) is not None
        except re.error:
            return False
    fl = f_str.lower()
    pl = p_str.lower()
    if modifier == "contains":
        return pl in fl
    if modifier == "startswith":
        return fl.startswith(pl)
    if modifier == "endswith":
        return fl.endswith(pl)
    if "*" in pl or "?" in pl:
        rx = "^" + re.escape(pl).replace(r"\*", ".*").replace(r"\?", ".") + "$"
        return re.match(rx, fl, re.S) is not None
    return fl == pl


def _eval_selection_dict(selection: dict[str, Any], lower_fields: dict[str, Any]) -> tuple[bool, bool]:
    """Returns (matched, saw_missing_field)."""
    missing = False
    for raw_key, expected in selection.items():
        parts = str(raw_key).split("|")
        fname = parts[0].lower()
        mods = [m.lower() for m in parts[1:]]
        mod = next((m for m in ("contains", "startswith", "endswith", "re", "cidr") if m in mods), "")
        need_all = "all" in mods
        if fname not in lower_fields:
            # Explicit null check matches missing; otherwise field is absent
            if expected is None:
                continue
            missing = True
            return False, missing
        val = lower_fields[fname]
        if isinstance(expected, list):
            hits = [_match_value_pattern(val, p, mod) for p in expected]
            if need_all and not all(hits):
                return False, missing
            if not need_all and not any(hits):
                return False, missing
        else:
            if not _match_value_pattern(val, expected, mod):
                return False, missing
    return True, missing


class _CondParser:
    """Strict recursive-descent parser for Sigma boolean conditions."""

    def __init__(self, tokens: list[str], sel_results: dict[str, tuple[bool, bool]]):
        self.tokens = tokens
        self.pos = 0
        self.sel = sel_results

    def peek(self) -> str | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def eat(self) -> str:
        t = self.tokens[self.pos]
        self.pos += 1
        return t

    def parse(self) -> bool:
        val = self.parse_or()
        if self.pos != len(self.tokens):
            raise ValueError(f"Unexpected trailing token: {self.tokens[self.pos]}")
        return val

    def parse_or(self) -> bool:
        left = self.parse_and()
        while (p := self.peek()) and p.lower() == "or":
            self.eat()
            right = self.parse_and()
            left = left or right
        return left

    def parse_and(self) -> bool:
        left = self.parse_not()
        while (p := self.peek()) and p.lower() == "and":
            self.eat()
            right = self.parse_not()
            left = left and right
        return left

    def parse_not(self) -> bool:
        if (p := self.peek()) and p.lower() == "not":
            self.eat()
            return not self.parse_not()
        return self.parse_atom()

    def parse_atom(self) -> bool:
        t = self.peek()
        if t is None:
            raise ValueError("Unexpected end of condition")
        if t == "(":
            self.eat()
            val = self.parse_or()
            if self.peek() != ")":
                raise ValueError("Missing closing parenthesis")
            self.eat()
            return val
        tl = t.lower()
        if tl.startswith("1 of ") or tl.startswith("all of "):
            self.eat()
            is_all = tl.startswith("all of ")
            target = t.split(None, 2)[2]
            if target.lower() == "them":
                matched_vals = [v[0] for k, v in self.sel.items() if not k.lower().startswith("filter")]
                if not matched_vals:
                    matched_vals = [v[0] for v in self.sel.values()]
            else:
                matched_vals = [v[0] for k, v in self.sel.items() if fnmatch.fnmatch(k.lower(), target.lower())]
            if not matched_vals:
                raise ValueError(f"Quantifier target matched 0 selections: {target}")
            return all(matched_vals) if is_all else any(matched_vals)
        if t in self.sel:
            self.eat()
            return self.sel[t][0]
        raise ValueError(f"Unknown selection identifier: {t}")


def evaluate_sigma_rule_detailed(rule_yaml: str, event_fields: dict[str, Any]) -> dict[str, Any]:
    """Strict 6-state Sigma evaluator returning status, matched bool & missing fields."""
    try:
        doc = yaml.safe_load(rule_yaml)
    except Exception as exc:
        return {"status": EvalStatus.ERROR.value, "matched": False, "reason": f"YAML parse error: {exc}"}
    if not isinstance(doc, dict):
        return {"status": EvalStatus.ERROR.value, "matched": False, "reason": "Rule YAML is not a mapping"}
    sup_ok, sup_reason = classify_sigma_support(doc)
    if not sup_ok:
        return {"status": EvalStatus.UNSUPPORTED.value, "matched": False, "reason": sup_reason}

    det = doc["detection"]
    cond = str(det["condition"]).strip()
    lower_fields = {k.lower(): v for k, v in event_fields.items()}

    sel_results: dict[str, tuple[bool, bool]] = {}
    any_missing_in_positive_sel = False
    missing_fields: set[str] = set()
    for k, v in det.items():
        if k == "condition":
            continue
        if isinstance(v, dict):
            res, miss = _eval_selection_dict(v, lower_fields)
            sel_results[k] = (res, miss)
            if miss and not k.lower().startswith("filter"):
                any_missing_in_positive_sel = True
                for rk in v.keys():
                    fn = str(rk).split("|", 1)[0]
                    if fn.lower() not in lower_fields:
                        missing_fields.add(fn)
        elif isinstance(v, list):
            branch_hits = []
            branch_miss = False
            for item in v:
                res, miss = _eval_selection_dict(item, lower_fields)
                branch_hits.append(res)
                if miss:
                    branch_miss = True
                    for rk in item.keys():
                        fn = str(rk).split("|", 1)[0]
                        if fn.lower() not in lower_fields:
                            missing_fields.add(fn)
            hit_any = any(branch_hits)
            sel_results[k] = (hit_any, branch_miss and not hit_any)
            if branch_miss and not hit_any and not k.lower().startswith("filter"):
                any_missing_in_positive_sel = True

    tokens = TOKEN_RE.findall(cond)
    # Verify tokenization consumed meaningful content
    if not tokens:
        return {"status": EvalStatus.UNSUPPORTED.value, "matched": False, "reason": f"Unparseable condition: {cond}"}
    try:
        parser = _CondParser(tokens, sel_results)
        matched = parser.parse()
    except Exception as exc:
        return {"status": EvalStatus.UNSUPPORTED.value, "matched": False, "reason": f"Condition parse error: {exc}"}

    if matched:
        return {"status": EvalStatus.MATCH.value, "matched": True, "reason": "Condition matched cleanly"}
    if any_missing_in_positive_sel and missing_fields:
        return {
            "status": EvalStatus.INSUFFICIENT_FIELDS.value,
            "matched": False,
            "reason": "Positive selection referenced absent event field(s)",
            "missing_fields": sorted(missing_fields),
        }
    return {"status": EvalStatus.NO_MATCH.value, "matched": False, "reason": "Cleanly evaluated to no match"}


def evaluate_sigma_rule_on_event(rule_yaml: str, event_fields: dict[str, Any]) -> bool:
    """Backward-compatible boolean wrapper (True strictly on EvalStatus.MATCH)."""
    return evaluate_sigma_rule_detailed(rule_yaml, event_fields)["status"] == EvalStatus.MATCH.value
