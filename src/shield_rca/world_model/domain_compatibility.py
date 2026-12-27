"""TRINETRA Phase 6.6.2 IPv4/IPv6 Domain Compatibility, OOD & Uncertainty Reliability Assessor.

Evaluates whether incoming telemetry conforms to the active model's training distribution without
confusing unfamiliar benign protocols (IPv6, NAT64 64:ff9b::, UDP/QUIC, DNS) for malicious attacks.

Guarantees:
- High-confidence neural predictions cannot override domain incompatibility or extreme OOD drift.
- Unsupported domains or severe feature shifts trigger explicit abstention / unsupported status.
- Live 280-D domains keep wall-clock horizons (30s..300s) disabled as None (N/A).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from .inference_preprocessor import PreprocessingResult


@dataclass(frozen=True)
class DomainCompatibilityAssessment:
    """Structured compatibility, OOD, and uncertainty assessment per inference window."""

    domain_requested: str
    model_training_domain: str
    compatibility_status: str  # COMPATIBLE | SHIFTED_COMPATIBLE | OOD_DOMAIN_SHIFT | UNSUPPORTED_DOMAIN
    domain_compatibility: float  # in [0.0, 1.0]
    ood_detected: bool
    ood_score: float
    ood_reasons: list[str]
    force_abstain: bool
    abstain_reason: str | None
    ipv6_fraction: float | None
    nat64_fraction: float | None
    udp_fraction: float | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class DomainCompatibilityAssessor:
    """Deterministic compatibility and OOD gatekeeper separating shift from attack probability."""

    def __init__(
        self,
        *,
        ood_z_gt3_shift_thr: float = 0.05,
        ood_z_gt3_abstain_thr: float = 0.14,
        ood_z_gt12_abstain_thr: float = 0.015,
        constant_violation_shift_thr: float = 0.15,
        raw_l2_extreme_thr: float = 1e14,
    ) -> None:
        self.ood_z_gt3_shift_thr = ood_z_gt3_shift_thr
        self.ood_z_gt3_abstain_thr = ood_z_gt3_abstain_thr
        self.ood_z_gt12_abstain_thr = ood_z_gt12_abstain_thr
        self.constant_violation_shift_thr = constant_violation_shift_thr
        self.raw_l2_extreme_thr = raw_l2_extreme_thr

    def assess_row(
        self,
        *,
        prep_res: PreprocessingResult,
        z_row: np.ndarray,
        effective_mask_row: np.ndarray,
        raw_row: np.ndarray,
        uncertainty: float,
        domain_requested: str,
        live_metadata: dict[str, Any] | None = None,
    ) -> DomainCompatibilityAssessment:
        """Assess compatibility for a single preprocessed state row (zero label assumptions)."""
        dom = str(domain_requested or "").strip().lower()
        model_dom = prep_res.contract.domain

        m = np.asarray(effective_mask_row, dtype=bool)
        raw = np.asarray(raw_row, dtype=np.float64)
        z = np.asarray(z_row, dtype=np.float64)

        active_cnt = int(np.sum(m))
        missing_frac = float(1.0 - np.mean(m)) if len(m) > 0 else 1.0
        raw_l2 = float(np.linalg.norm(np.nan_to_num(raw, nan=0.0, posinf=1e18, neginf=-1e18)))

        if active_cnt > 0:
            z_active = np.abs(z[m])
            z_gt3 = float(np.mean(z_active > 3.0))
            clip_thr = float(prep_res.contract.clip_z or 12.0) - 1e-4
            z_gt12 = float(np.mean(z_active >= clip_thr))
            mean_abs_z = float(np.mean(z_active))
        else:
            z_gt3 = 1.0
            z_gt12 = 1.0
            mean_abs_z = 0.0

        const_viol = prep_res.constant_violation_frac
        ood_reasons: list[str] = []

        if raw_l2 > self.raw_l2_extreme_thr:
            ood_reasons.append(f"EXTREME_RAW_SCALE (L2={raw_l2:.2e})")
        if z_gt12 >= self.ood_z_gt12_abstain_thr:
            ood_reasons.append(f"CLIPPED_Z_SATURATION ({z_gt12 * 100:.1f}% >= clip_z)")
        if z_gt3 >= self.ood_z_gt3_shift_thr:
            ood_reasons.append(f"FEATURE_DISTRIBUTION_DRIFT ({z_gt3 * 100:.1f}% dims |z|>3)")
        if const_viol >= self.constant_violation_shift_thr:
            ood_reasons.append(f"CONSTANT_MASK_MISMATCH ({const_viol * 100:.1f}% trained-constant dims non-zero)")
        if uncertainty > 2.5:
            ood_reasons.append(f"ELEVATED_MODEL_UNCERTAINTY ({uncertainty:.3f})")

        ipv6_frac = live_metadata.get("ipv6_fraction") if live_metadata else None
        nat64_frac = live_metadata.get("nat64_fraction") if live_metadata else None
        udp_frac = live_metadata.get("udp_fraction") if live_metadata else None

        is_live_consumer = dom == "live_280d"
        if is_live_consumer and ipv6_frac is not None and float(ipv6_frac) >= 0.20:
            ood_reasons.append(f"IPV6_LIVE_DOMAIN_SHIFT ({float(ipv6_frac) * 100:.1f}% IPv6 vs legacy IPv4 train)")

        # Penalty score combining z-drift, clip saturation, and untrained-constant mismatches
        shift_penalty = (
            min(0.45, z_gt3 * 2.5)
            + min(0.30, z_gt12 * 10.0)
            + min(0.20, const_viol * 0.25)
            + (0.15 if is_live_consumer else 0.0)
        )
        domain_compat = float(np.clip(1.0 - shift_penalty, 0.05, 1.0))
        ood_score = float(np.clip(0.50 * min(1.0, z_gt3 / 0.15) + 0.30 * min(1.0, z_gt12 / 0.03) + 0.20 * min(1.0, const_viol), 0.0, 1.0))

        force_abstain = False
        abstain_reason: str | None = None

        if raw_l2 > self.raw_l2_extreme_thr or z_gt12 >= self.ood_z_gt12_abstain_thr or z_gt3 >= self.ood_z_gt3_abstain_thr:
            comp_status = "OOD_DOMAIN_SHIFT"
            force_abstain = True
            abstain_reason = "; ".join(ood_reasons[:2]) or "OOD_FEATURE_DRIFT"
        elif domain_compat < 0.45:
            comp_status = "UNSUPPORTED_DOMAIN"
            force_abstain = True
            abstain_reason = f"DOMAIN_COMPATIBILITY_TOO_LOW ({domain_compat:.2f} < 0.45)"
        elif ood_reasons:
            comp_status = "SHIFTED_COMPATIBLE"
        else:
            comp_status = "COMPATIBLE"

        ood_detected = bool(force_abstain or z_gt3 >= self.ood_z_gt3_shift_thr or uncertainty > 2.5)

        # In live_280d consumer Wi-Fi observation, unfamiliar IPv6/UDP drift must remain
        # strictly gated if missingness is high or compat falls below minimum threshold.
        if missing_frac > 0.45:
            force_abstain = True
            abstain_reason = f"HIGH_MISSING_FEATURES ({missing_frac:.3f})"

        return DomainCompatibilityAssessment(
            domain_requested=dom,
            model_training_domain=model_dom,
            compatibility_status=comp_status,
            domain_compatibility=round(domain_compat, 4),
            ood_detected=ood_detected,
            ood_score=round(ood_score, 4),
            ood_reasons=ood_reasons,
            force_abstain=force_abstain,
            abstain_reason=abstain_reason,
            ipv6_fraction=float(ipv6_frac) if ipv6_frac is not None else None,
            nat64_fraction=float(nat64_frac) if nat64_frac is not None else None,
            udp_fraction=float(udp_frac) if udp_frac is not None else None,
        )
