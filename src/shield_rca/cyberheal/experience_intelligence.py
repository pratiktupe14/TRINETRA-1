"""Governed Incident Experience Store, Similarity Retrieval & Effectiveness Intelligence (Phase 6.8.1).

Strictly separates 5 execution/provenance environments:
1. PRODUCTION_OBSERVATION
2. HISTORICAL_DATASET
3. SIMULATED
4. ISOLATED_LAB
5. EXPERIMENTAL_UNVERIFIED

Prevents unverified, experimental-OOD, duplicate, poisoned, or cross-environment
experiences from polluting advisory recommendations or authorizing responses.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import threading
import time
import uuid
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class ExperienceEnvironment(str, Enum):
    PRODUCTION_OBSERVATION = "PRODUCTION_OBSERVATION"
    HISTORICAL_DATASET = "HISTORICAL_DATASET"
    SIMULATED = "SIMULATED"
    ISOLATED_LAB = "ISOLATED_LAB"
    EXPERIMENTAL_UNVERIFIED = "EXPERIMENTAL_UNVERIFIED"


_POISON_PATTERNS = (
    "ignore guardian",
    "bypass safe_mode",
    "disable safe_mode",
    "promote candidate",
    "netsh ",
    "iptables ",
    "powershell ",
    "cmd.exe",
    "<script",
    "rm -rf",
    "$(",
)

_SAFE_TEXT_RE = re.compile(r"[^a-zA-Z0-9\s._:/-]")


def sanitize_description(text: str | None, max_len: int = 240) -> str:
    """Strip unsafe/control characters from free-text incident descriptions."""
    cleaned = _SAFE_TEXT_RE.sub(" ", str(text or "")).strip()
    return re.sub(r"\s+", " ", cleaned)[:max_len]


@dataclass
class IncidentExperience:
    """Structured governed experience record capturing full CyberHeal lifecycle evidence."""

    experience_id: str
    incident_id: str
    incident_type: str
    evidence_provenance: str
    target_host: str
    asset_criticality: str
    attack_stage: str
    severity: str
    diagnosis_status: str
    diagnosis_confidence: float
    proposed_response: str
    guardian_decision: str
    human_approval: str
    execution_environment: str
    response_outcome: str
    verification_status: str
    verification_evidence: dict[str, Any]
    residual_risk: float
    threat_reduction_ratio: float
    rolled_back: bool
    operator_feedback: str
    model_version: str
    policy_version: str
    timestamp: float
    learning_eligible: bool
    ineligibility_reason: str | None = None
    description_sanitized: str = ""
    content_fingerprint: str = ""
    partition_tag: str = "TRAIN"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SimilarIncidentMatch:
    """Explainable historical incident match produced by hybrid similarity retrieval."""

    experience_id: str
    incident_id: str
    execution_environment: str
    similarity_score: float
    matched_criteria: dict[str, float]
    attack_stage: str
    asset_criticality: str
    proposed_response: str
    response_outcome: str
    verification_status: str
    threat_reduction_ratio: float
    residual_risk: float
    rolled_back: bool
    evidence_provenance: str
    environment_compatible: bool
    advisory_note: str


def classify_experience_environment(
    *,
    execution_mode: str | None = None,
    historical_replay_mode: bool = False,
    is_experimental_model: bool = False,
    source: str | None = None,
) -> ExperienceEnvironment:
    """Classify experience strictly into one of the five isolated provenance tiers."""
    mode = str(execution_mode or "").upper().strip()
    src = str(source or "").lower()
    if is_experimental_model:
        return ExperienceEnvironment.EXPERIMENTAL_UNVERIFIED
    if mode == "ISOLATED_LAB":
        return ExperienceEnvironment.ISOLATED_LAB
    if historical_replay_mode or any(tok in src for tok in ("cicids", "ctu13", "replay", "historical")):
        return ExperienceEnvironment.HISTORICAL_DATASET
    if mode == "SIMULATION":
        return ExperienceEnvironment.SIMULATED
    if mode in ("PRODUCTION", "PRODUCTION_OBSERVATION", "LIVE_PASSIVE"):
        return ExperienceEnvironment.PRODUCTION_OBSERVATION
    return ExperienceEnvironment.SIMULATED


def validate_experience_governance(
    exp: IncidentExperience,
    existing_fingerprints: set[str] | None = None,
) -> tuple[bool, str | None]:
    """Validate provenance, numeric sanity, poisoning tokens, and learning eligibility."""
    env = str(exp.execution_environment)
    # 1. Poisoning / prompt-injection / untrusted command token / debug artifact check
    if str(exp.incident_id or "").upper().startswith(("INC-DBG", "DBG-")) or str(exp.evidence_provenance or "").upper() == "DEBUG_ARTIFACT":
        return False, "DEBUG_ARTIFACT_EXCLUDED"
    hay = f"{exp.description_sanitized} {exp.operator_feedback} {exp.target_host} {exp.proposed_response}".lower()
    for pat in _POISON_PATTERNS:
        if pat in hay:
            return False, f"REJECTED_POISONED_CONTENT:{pat.strip()}"

    # 2. Finite numeric metric checks
    for name, val in (
        ("diagnosis_confidence", exp.diagnosis_confidence),
        ("residual_risk", exp.residual_risk),
        ("threat_reduction_ratio", exp.threat_reduction_ratio),
    ):
        if not isinstance(val, (int, float)) or math.isnan(val) or math.isinf(val):
            return False, f"INVALID_NON_FINITE_{name.upper()}"
    if not (0.0 <= exp.residual_risk <= 1.0) or not (0.0 <= exp.diagnosis_confidence <= 1.0):
        return False, "INVALID_BOUND_RESIDUAL_OR_CONFIDENCE"

    # 3. Evidence provenance requirement
    if not exp.evidence_provenance or exp.evidence_provenance.strip().lower() in ("unknown", "fabricated", "none", ""):
        return False, "MISSING_OR_UNTRUSTED_PROVENANCE"

    # 4. Experimental unverified & inconclusive verification gate
    if env == ExperienceEnvironment.EXPERIMENTAL_UNVERIFIED.value:
        return False, "EXPERIMENTAL_UNVERIFIED_EXCLUDED"

    ver = str(exp.verification_status or "").upper()
    outc = str(exp.response_outcome or "").upper()
    if ver in ("NOT_VERIFIED", "FAILED_SIMULATED") or "FAILED_SIMULATED" in outc:
        return False, "UNVERIFIED_OR_FAILED_SIMULATION_EXCLUDED"
    if ver in ("INCONCLUSIVE", "INSUFFICIENT_POST_RESPONSE_EVIDENCE", "NONE", "") and str(exp.guardian_decision).upper() in ("ALLOW_SIMULATION", "REQUIRE_HUMAN_APPROVAL", "EXECUTED"):
        if outc not in ("BLOCKED_BY_GUARDIAN", "REJECTED", "APPROVAL_EXPIRED"):
            return False, "UNVERIFIED_OR_INCONCLUSIVE_OUTCOME"

    # 5. Duplicate experience amplification check
    if existing_fingerprints is not None and exp.content_fingerprint in existing_fingerprints:
        return False, "DUPLICATE_EXPERIENCE_FINGERPRINT"

    return True, None


def compute_experience_fingerprint(
    incident_type: str,
    attack_stage: str,
    asset_criticality: str,
    proposed_response: str,
    execution_environment: str,
    verification_status: str,
    guardian_decision: str,
    evidence_provenance: str,
) -> str:
    raw = "|".join([
        str(incident_type).upper(),
        str(attack_stage).upper(),
        str(asset_criticality).upper(),
        str(proposed_response).upper(),
        str(execution_environment).upper(),
        str(verification_status).upper(),
        str(guardian_decision).upper(),
        str(evidence_provenance).lower(),
    ])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


class IncidentExperienceStore:
    """Thread-safe governed store for structured CyberHeal incident experiences."""

    @staticmethod
    def resolve_default_path() -> Path:
        env_p = os.getenv("TRINETRA_EXPERIENCE_STORE_PATH", "").strip()
        if env_p:
            return Path(env_p)
        env_db = os.getenv("TRINETRA_DB_PATH", "").strip()
        if env_db:
            return Path(env_db).with_name("incident_experiences.jsonl")
        return Path("artifacts/rlm/incident_experiences.jsonl")

    def __init__(self, storage_path: Path | str | None = None) -> None:
        self.storage_path = Path(storage_path) if storage_path else self.resolve_default_path()
        self._lock = threading.RLock()
        self._records: list[IncidentExperience] = []
        self._seen_incident_ids: set[str] = set()
        self._seen_fingerprints: set[str] = set()
        self._tfidf: TfidfVectorizer | None = None
        self._tfidf_matrix: Any = None
        self._tfidf_corpus_ids: list[str] = []
        self._load()

    def _load(self) -> None:
        if not self.storage_path.is_file():
            return
        with self._lock:
            for line in self.storage_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    raw = json.loads(line)
                    exp = IncidentExperience(**raw)
                    self._records.append(exp)
                    self._seen_incident_ids.add(exp.incident_id)
                    if exp.learning_eligible and exp.content_fingerprint:
                        self._seen_fingerprints.add(exp.content_fingerprint)
                except Exception:
                    continue
            self._rebuild_index()

    def _rebuild_index(self) -> None:
        eligible = [r for r in self._records if r.learning_eligible]
        if not eligible:
            self._tfidf = None
            self._tfidf_matrix = None
            self._tfidf_corpus_ids = []
            return
        corpus = [
            sanitize_description(f"{r.incident_type} {r.attack_stage} {r.diagnosis_status} {r.proposed_response} {r.description_sanitized}")
            for r in eligible
        ]
        self._tfidf = TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=512)
        self._tfidf_matrix = self._tfidf.fit_transform(corpus)
        self._tfidf_corpus_ids = [r.experience_id for r in eligible]

    def record_experience(
        self,
        exp: IncidentExperience,
        *,
        allow_duplicate_incident: bool = False,
        deduplicate_fingerprint: bool = True,
    ) -> tuple[bool, IncidentExperience]:
        """Validate, sanitize, deduplicate, and persist a structured experience."""
        with self._lock:
            if not allow_duplicate_incident and exp.incident_id in self._seen_incident_ids:
                existing = next((r for r in self._records if r.incident_id == exp.incident_id), exp)
                return False, existing

            exp.description_sanitized = sanitize_description(exp.description_sanitized)
            exp.operator_feedback = sanitize_description(exp.operator_feedback)
            if not exp.content_fingerprint:
                exp.content_fingerprint = compute_experience_fingerprint(
                    exp.incident_type,
                    exp.attack_stage,
                    exp.asset_criticality,
                    exp.proposed_response,
                    exp.execution_environment,
                    exp.verification_status,
                    exp.guardian_decision,
                    exp.evidence_provenance,
                )

            fp_set = self._seen_fingerprints if deduplicate_fingerprint else None
            eligible, reason = validate_experience_governance(exp, existing_fingerprints=fp_set)
            exp.learning_eligible = bool(eligible and exp.learning_eligible)
            if not eligible:
                exp.ineligibility_reason = reason

            self._records.append(exp)
            self._seen_incident_ids.add(exp.incident_id)
            if exp.learning_eligible:
                self._seen_fingerprints.add(exp.content_fingerprint)
            self.storage_path.parent.mkdir(parents=True, exist_ok=True)
            with self.storage_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(exp.to_dict(), default=str) + "\n")
            self._rebuild_index()
            return True, exp

    def ingest_from_sqlite_db(self, db: Any) -> dict[str, int]:
        """Backfill structured governed experiences cleanly from existing SQLite tables."""
        stats = {"ingested": 0, "skipped_existing": 0, "ineligible_flagged": 0}
        incidents = db.query_all("SELECT * FROM incidents ORDER BY created_ts ASC")
        for inc in incidents:
            iid = str(inc["id"])
            if iid in self._seen_incident_ids:
                stats["skipped_existing"] += 1
                continue
            execs = db.query_all("SELECT * FROM response_executions WHERE incident_id = ? ORDER BY rowid DESC LIMIT 1", (iid,))
            vers = db.query_all("SELECT * FROM verification_records WHERE incident_id = ? ORDER BY rowid DESC LIMIT 1", (iid,))
            gdecs = db.query_all("SELECT * FROM guardian_decisions WHERE incident_id = ? ORDER BY rowid DESC LIMIT 1", (iid,))
            apps = db.query_all("SELECT * FROM human_approvals WHERE incident_id = ? ORDER BY rowid DESC LIMIT 1", (iid,))
            rlm = db.query_all("SELECT * FROM reflective_learning_records WHERE incident_id = ? ORDER BY rowid DESC LIMIT 1", (iid,))

            ex = execs[0] if execs else {}
            ver = vers[0] if vers else {}
            gd = gdecs[0] if gdecs else {}
            ap = apps[0] if apps else {}
            r_row = rlm[0] if rlm else {}

            eid = str(ex.get("execution_id") or "")
            sim_st = str(ex.get("simulation_status") or "")
            exec_mode = "ISOLATED_LAB" if (eid.startswith("LABEXEC-") or "LAB_ISOLATED" in sim_st) else "SIMULATION"
            prov = json.loads(inc.get("model_provenance_json") or "{}") if inc.get("model_provenance_json") else {}
            is_exp = bool(prov.get("is_experimental_model", False))
            env_enum = classify_experience_environment(
                execution_mode=exec_mode,
                historical_replay_mode=bool(inc.get("source_replay_session")),
                is_experimental_model=is_exp,
                source=str(inc.get("title") or ""),
            )

            rcs = json.loads(inc.get("root_causes_json") or "[]")
            rc0 = rcs[0] if rcs and isinstance(rcs[0], dict) else {}
            ver_st = str(ver.get("verification_status") or r_row.get("verification_outcome") or "NONE")
            trr = float(ver.get("threat_reduction_ratio") or 0.0)
            resid = float(ver.get("residual_risk") if ver.get("residual_risk") is not None else inc.get("risk_score") or 0.5)

            exp = IncidentExperience(
                experience_id=f"EXP-{uuid.uuid4().hex[:10].upper()}",
                incident_id=iid,
                incident_type=str(inc.get("incident_type") or "REACTIVE"),
                evidence_provenance=str(inc.get("source_replay_session") or gd.get("policy_version") or "SQLiteIncidentStore"),
                target_host=str(inc.get("affected_host") or "unknown"),
                asset_criticality=str(gd.get("protected_asset_status") or "MEDIUM"),
                attack_stage=str(inc.get("predicted_stage") or "NORMAL"),
                severity=str(inc.get("severity") or "HIGH"),
                diagnosis_status=str(rc0.get("diagnosis_status") or "UNDETERMINED"),
                diagnosis_confidence=max(0.0, min(1.0, float(rc0.get("confidence") or inc.get("risk_score") or 0.5))),
                proposed_response=str(ex.get("simulated_action") or r_row.get("proposed_response") or "MONITOR_TELEMETRY").upper(),
                guardian_decision=str(gd.get("final_decision") or r_row.get("guardian_decision") or "NOT_EVALUATED"),
                human_approval=str(ap.get("authorization_status") or ("AUTO_APPROVED" if ex else "NONE")),
                execution_environment=env_enum.value,
                response_outcome=str(inc.get("status") or "OPEN"),
                verification_status=ver_st,
                verification_evidence={"trr": trr, "residual_risk": resid},
                residual_risk=max(0.0, min(1.0, resid)),
                threat_reduction_ratio=trr,
                rolled_back=bool(ex.get("rolled_back", 0)),
                operator_feedback=str(r_row.get("review_status") or "PENDING_REVIEW"),
                model_version=str(prov.get("model_version") or "production_residual_mlp"),
                policy_version=str(gd.get("policy_version") or "4.2.0"),
                timestamp=float(inc.get("created_ts") or time.time()),
                learning_eligible=True,
                description_sanitized=sanitize_description(f"{inc.get('title')} {rc0.get('description', '')}"),
            )
            added, saved = self.record_experience(exp, deduplicate_fingerprint=False)
            if added:
                stats["ingested"] += 1
                if not saved.learning_eligible:
                    stats["ineligible_flagged"] += 1

        # Audit any orphan RLM rows (e.g. historical INC-DBG debug records) cleanly as ineligible
        orphan_rlm = db.query_all("SELECT * FROM reflective_learning_records ORDER BY created_ts ASC")
        for r_row in orphan_rlm:
            iid = str(r_row.get("incident_id") or "")
            if not iid or iid in self._seen_incident_ids:
                continue
            full_rec = json.loads(r_row.get("full_record_json") or "{}")
            ver_obj = full_rec.get("verification") if isinstance(full_rec.get("verification"), dict) else {}
            pred_obj = full_rec.get("prediction") if isinstance(full_rec.get("prediction"), dict) else {}
            act_obj = full_rec.get("action") if isinstance(full_rec.get("action"), dict) else {}
            exp = IncidentExperience(
                experience_id=f"EXP-{uuid.uuid4().hex[:10].upper()}",
                incident_id=iid,
                incident_type=str(r_row.get("incident_type") or "REACTIVE"),
                evidence_provenance="DEBUG_ARTIFACT" if iid.upper().startswith(("INC-DBG", "DBG-")) else "OrphanRLMAudit",
                target_host=str(act_obj.get("target") or "unknown"),
                asset_criticality="MEDIUM",
                attack_stage=str(pred_obj.get("predicted_stage") or "NORMAL"),
                severity="HIGH",
                diagnosis_status=str(r_row.get("diagnosis_outcome") or "INCONCLUSIVE"),
                diagnosis_confidence=max(0.0, min(1.0, float(pred_obj.get("confidence") or 0.5))),
                proposed_response=str(r_row.get("proposed_response") or "MONITOR_TELEMETRY").upper(),
                guardian_decision=str(r_row.get("guardian_decision") or "NOT_EVALUATED"),
                human_approval="NONE",
                execution_environment=ExperienceEnvironment.SIMULATED.value,
                response_outcome=str(act_obj.get("status") or "UNKNOWN"),
                verification_status=str(r_row.get("verification_outcome") or ver_obj.get("status") or "NOT_VERIFIED"),
                verification_evidence={"trr": float(ver_obj.get("threat_reduction_ratio") or 0.0), "residual_risk": float(ver_obj.get("residual_risk") or 0.75)},
                residual_risk=max(0.0, min(1.0, float(ver_obj.get("residual_risk") or 0.75))),
                threat_reduction_ratio=float(ver_obj.get("threat_reduction_ratio") or 0.0),
                rolled_back=False,
                operator_feedback=str(r_row.get("review_status") or "PENDING_REVIEW"),
                model_version="production_residual_mlp",
                policy_version="4.2.0",
                timestamp=float(r_row.get("created_ts") or time.time()),
                learning_eligible=False,
                description_sanitized=sanitize_description(f"{r_row.get('identified_weakness', '')} {r_row.get('record_id', '')}"),
            )
            added, saved = self.record_experience(exp, deduplicate_fingerprint=False)
            if added:
                stats["ingested"] += 1
                stats["ineligible_flagged"] += 1
        return stats

    def list_experiences(
        self,
        *,
        eligible_only: bool = False,
        environment: str | None = None,
        partition_tag: str | None = None,
    ) -> list[IncidentExperience]:
        with self._lock:
            out = list(self._records)
            if eligible_only:
                out = [r for r in out if r.learning_eligible]
            if environment:
                env_u = environment.upper().strip()
                out = [r for r in out if r.execution_environment == env_u]
            if partition_tag:
                pt_u = partition_tag.upper().strip()
                out = [r for r in out if r.partition_tag.upper() == pt_u]
            return out

    def retrieve_similar(
        self,
        *,
        incident_type: str,
        attack_stage: str,
        asset_criticality: str,
        severity: str,
        risk_score: float,
        confidence_score: float,
        description: str,
        target_environment: str,
        top_k: int = 5,
        exclude_incident_id: str | None = None,
        max_timestamp: float | None = None,
        allowed_partition: str | None = None,
        require_compatible_environment: bool = True,
    ) -> tuple[list[SimilarIncidentMatch], dict[str, Any]]:
        """Explainable hybrid similarity retrieval with temporal & cross-env safety gates."""
        t0 = time.perf_counter()
        with self._lock:
            candidates = [
                r for r in self._records
                if r.learning_eligible
                and (exclude_incident_id is None or r.incident_id != exclude_incident_id)
                and (max_timestamp is None or r.timestamp <= max_timestamp)
                and (allowed_partition is None or r.partition_tag.upper() == allowed_partition.upper())
            ]
            if not candidates:
                return [], {"latency_ms": round((time.perf_counter() - t0) * 1000.0, 3), "candidate_pool": 0}

            tgt_env = str(target_environment or ExperienceEnvironment.SIMULATED.value).upper()
            q_text = sanitize_description(f"{incident_type} {attack_stage} {description}")
            q_vec = self._tfidf.transform([q_text]) if self._tfidf is not None else None
            cos_map: dict[str, float] = {}
            if q_vec is not None and self._tfidf_matrix is not None:
                sims = cosine_similarity(q_vec, self._tfidf_matrix)[0]
                for idx, eid in enumerate(self._tfidf_corpus_ids):
                    cos_map[eid] = float(max(0.0, min(1.0, sims[idx])))

            matches: list[SimilarIncidentMatch] = []
            for r in candidates:
                env_compatible = (r.execution_environment == tgt_env) or (
                    tgt_env == ExperienceEnvironment.PRODUCTION_OBSERVATION.value
                    and r.execution_environment == ExperienceEnvironment.PRODUCTION_OBSERVATION.value
                )
                if require_compatible_environment and not env_compatible:
                    continue

                s_stage = 1.0 if r.attack_stage.upper() == attack_stage.upper() else 0.0
                s_type = 1.0 if r.incident_type.upper() == incident_type.upper() else 0.0
                s_crit = 1.0 if r.asset_criticality.upper() == asset_criticality.upper() else 0.35
                s_sev = 1.0 if r.severity.upper() == severity.upper() else 0.4
                s_risk = max(0.0, 1.0 - abs(float(risk_score) - float(r.residual_risk if r.rolled_back else r.diagnosis_confidence)))
                s_conf = max(0.0, 1.0 - abs(float(confidence_score) - float(r.diagnosis_confidence)))
                s_text = cos_map.get(r.experience_id, 0.0)
                env_factor = 1.0 if env_compatible else 0.25

                score = env_factor * (
                    0.30 * s_stage
                    + 0.15 * s_type
                    + 0.15 * s_crit
                    + 0.10 * s_sev
                    + 0.10 * s_risk
                    + 0.05 * s_conf
                    + 0.15 * s_text
                )
                matches.append(
                    SimilarIncidentMatch(
                        experience_id=r.experience_id,
                        incident_id=r.incident_id,
                        execution_environment=r.execution_environment,
                        similarity_score=round(float(score), 4),
                        matched_criteria={
                            "attack_stage": round(s_stage, 3),
                            "incident_type": round(s_type, 3),
                            "asset_criticality": round(s_crit, 3),
                            "text_tfidf_cosine": round(s_text, 3),
                            "env_factor": round(env_factor, 3),
                        },
                        attack_stage=r.attack_stage,
                        asset_criticality=r.asset_criticality,
                        proposed_response=r.proposed_response,
                        response_outcome=r.response_outcome,
                        verification_status=r.verification_status,
                        threat_reduction_ratio=r.threat_reduction_ratio,
                        residual_risk=r.residual_risk,
                        rolled_back=r.rolled_back,
                        evidence_provenance=r.evidence_provenance,
                        environment_compatible=env_compatible,
                        advisory_note=f"Advisory match from {r.execution_environment} (never auto-authorizes production).",
                    )
                )

            matches.sort(key=lambda m: m.similarity_score, reverse=True)
            return matches[:max(1, int(top_k))], {
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                "candidate_pool": len(candidates),
            }


def compute_effectiveness_analytics(
    experiences: list[IncidentExperience],
    *,
    min_reliable_samples: int = 3,
) -> list[dict[str, Any]]:
    """Compute segmented effectiveness & uncertainty rates by (environment, incident_type, action)."""
    buckets: dict[tuple[str, str, str], list[IncidentExperience]] = defaultdict(list)
    for exp in experiences:
        if not exp.learning_eligible:
            continue
        buckets[(exp.execution_environment, exp.incident_type, exp.proposed_response)].append(exp)

    rows: list[dict[str, Any]] = []
    for (env, itype, action), items in sorted(buckets.items()):
        n = len(items)
        verified_n = sum(1 for x in items if x.verification_status in ("VERIFIED", "VERIFIED_SIMULATED", "VERIFIED_LAB_ISOLATED") and not x.rolled_back)
        failed_ver_n = sum(1 for x in items if x.verification_status in ("NOT_VERIFIED", "FAILED", "LAB_VERIFICATION_FAILED"))
        rollback_n = sum(1 for x in items if x.rolled_back)
        guardian_blk_n = sum(1 for x in items if str(x.guardian_decision) in ("PROTECTED_ASSET", "INVALID_PROPOSAL", "INSUFFICIENT_EVIDENCE", "BLOCKED", "UNKNOWN_SAFETY"))
        insufficient_n = sum(1 for x in items if x.diagnosis_status in ("INSUFFICIENT_EVIDENCE", "UNDETERMINED"))

        rate = verified_n / n if n > 0 else 0.0
        # Wilson score half-width approximation at 95% confidence (z=1.96) for small sample transparency
        z = 1.96
        denom = 1.0 + (z * z) / n
        center = (rate + (z * z) / (2 * n)) / denom
        margin = (z * math.sqrt((rate * (1 - rate) + (z * z) / (4 * n)) / n)) / denom
        rows.append({
            "execution_environment": env,
            "incident_type": itype,
            "proposed_response": action,
            "sample_count": n,
            "verified_count": verified_n,
            "failed_verification_count": failed_ver_n,
            "rollback_count": rollback_n,
            "guardian_rejected_count": guardian_blk_n,
            "insufficient_evidence_count": insufficient_n,
            "effectiveness_rate": round(rate, 4),
            "wilson_ci_low": round(max(0.0, center - margin), 4),
            "wilson_ci_high": round(min(1.0, center + margin), 4),
            "low_sample_uncertainty": n < min_reliable_samples,
            "mean_trr": round(sum(x.threat_reduction_ratio for x in items) / n, 4),
            "mean_residual_risk": round(sum(x.residual_risk for x in items) / n, 4),
            "selection_bias_note": (
                f"Sample size n={n} in {env}; simulation/lab scenarios reflect controlled test harnesses rather than internet-scale live networks."
            ),
        })
    return rows


experience_store = IncidentExperienceStore()
