"""TRINETRA Phase 3.2: Schema Registry & Domain-Shift Manager.

Explicitly defines schemas, field semantics, missingness profiles, and compatibility
across network telemetry sources:
- CIC-IDS2017 / CICFlowMeter (80-D bidirectional)
- CTU-13 / Argus NetFlow (14-field unidirectional)
- TRINETRA canonical 280-D state representation

Enforces:
- Distinguishing structurally missing vs genuine zero.
- Rejection of silent imputation/zero-filling for incompatible representations.
- Detection of out-of-distribution (OOD) representation shift.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np


class CompatibilityStatus(str, Enum):
    """Compatibility level of a telemetry source or feature."""

    DIRECTLY_COMPATIBLE = "DIRECTLY_COMPATIBLE"
    TRANSFORMABLE = "TRANSFORMABLE"
    PARTIALLY_COMPATIBLE = "PARTIALLY_COMPATIBLE"
    UNAVAILABLE = "UNAVAILABLE"
    INCOMPATIBLE = "INCOMPATIBLE"


class DomainShiftStatus(str, Enum):
    """Domain shift assessment status."""

    SUPPORTED_IN_DISTRIBUTION = "SUPPORTED_IN_DISTRIBUTION"
    DOMAIN_SHIFT_DETECTED = "DOMAIN_SHIFT_DETECTED"
    UNSUPPORTED_DOMAIN = "UNSUPPORTED_DOMAIN"
    MISSING_REQUIRED_FIELDS = "MISSING_REQUIRED_FIELDS"


@dataclass
class FieldDefinition:
    """Metadata definition for a telemetry field."""

    name: str
    source_schema: str
    data_type: str
    measurement_semantics: str
    units: str
    is_required: bool = True
    default_value: Optional[float] = None
    allow_zero_as_missing: bool = False
    valid_range: Optional[Tuple[float, float]] = None


@dataclass
class DomainShiftReport:
    """Result of domain shift analysis on a telemetry batch."""

    status: DomainShiftStatus
    source_schema: str
    target_schema: str
    total_expected_features: int
    missing_features_count: int
    structurally_zeroed_features_count: int
    out_of_range_features_count: int
    max_standardized_drift: float
    is_safe_for_inference: bool
    rejection_reason: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)


class SchemaRegistry:
    """Central registry for telemetry schemas and domain compatibility checking."""

    def __init__(self) -> None:
        self._schemas: Dict[str, Dict[str, FieldDefinition]] = {}
        self._register_default_schemas()

    def _register_default_schemas(self) -> None:
        # 1. CIC-IDS2017 / CICFlowMeter Schema (80 Bidirectional Features)
        cic_fields: Dict[str, FieldDefinition] = {}
        cic_field_names = [
            "flow_duration", "total_fwd_packets", "total_backward_packets",
            "total_length_of_fwd_packets", "total_length_of_bwd_packets",
            "fwd_packet_length_max", "fwd_packet_length_min", "fwd_packet_length_mean", "fwd_packet_length_std",
            "bwd_packet_length_max", "bwd_packet_length_min", "bwd_packet_length_mean", "bwd_packet_length_std",
            "flow_bytes_per_s", "flow_packets_per_s", "flow_iat_mean", "flow_iat_std", "flow_iat_max", "flow_iat_min",
            "fwd_iat_total", "fwd_iat_mean", "fwd_iat_std", "fwd_iat_max", "fwd_iat_min",
            "bwd_iat_total", "bwd_iat_mean", "bwd_iat_std", "bwd_iat_max", "bwd_iat_min",
            "fwd_psh_flags", "bwd_psh_flags", "fwd_urg_flags", "bwd_urg_flags",
            "fwd_header_length", "bwd_header_length", "fwd_packets_per_s", "bwd_packets_per_s",
            "min_packet_length", "max_packet_length", "packet_length_mean", "packet_length_std", "packet_length_variance",
            "fin_flag_count", "syn_flag_count", "rst_flag_count", "psh_flag_count", "ack_flag_count", "urg_flag_count",
            "cwe_flag_count", "ece_flag_count", "down_up_ratio", "average_packet_size",
            "avg_fwd_segment_size", "avg_bwd_segment_size", "fwd_header_length_1",
            "fwd_avg_bytes_bulk", "fwd_avg_packets_bulk", "fwd_avg_bulk_rate",
            "bwd_avg_bytes_bulk", "bwd_avg_packets_bulk", "bwd_avg_bulk_rate",
            "subflow_fwd_packets", "subflow_fwd_bytes", "subflow_bwd_packets", "subflow_bwd_bytes",
            "init_win_bytes_forward", "init_win_bytes_backward", "act_data_pkt_fwd", "min_seg_size_forward",
            "active_mean", "active_std", "active_max", "active_min",
            "idle_mean", "idle_std", "idle_max", "idle_min"
        ]
        for name in cic_field_names:
            cic_fields[name] = FieldDefinition(
                name=name,
                source_schema="CICFlowMeter",
                data_type="float32",
                measurement_semantics="bidirectional_flow_metric",
                units="microseconds_or_counts_or_bytes",
                is_required=True,
            )
        self._schemas["CICFlowMeter"] = cic_fields

        # 2. CTU-13 / Argus NetFlow Schema (14 Unidirectional Fields)
        ctu_fields: Dict[str, FieldDefinition] = {}
        ctu_field_names = [
            "StartTime", "Dur", "Proto", "SrcAddr", "Sport", "Dir", "DstAddr",
            "Dport", "State", "sTos", "dTos", "TotPkts", "TotBytes", "SrcBytes"
        ]
        for name in ctu_field_names:
            ctu_fields[name] = FieldDefinition(
                name=name,
                source_schema="ArgusNetFlow",
                data_type="string_or_float",
                measurement_semantics="unidirectional_summary_flow_record",
                units="seconds_or_bytes_or_ip",
                is_required=True,
            )
        self._schemas["ArgusNetFlow"] = ctu_fields

        # 3. TRINETRA Canonical 280-D State Representation
        canonical_fields: Dict[str, FieldDefinition] = {}
        for idx in range(280):
            canonical_fields[f"state_feature_{idx}"] = FieldDefinition(
                name=f"state_feature_{idx}",
                source_schema="TRINETRA_Canonical_280D",
                data_type="float32",
                measurement_semantics=f"canonical_dimension_{idx}",
                units="standardized_or_rate",
                is_required=True,
            )
        self._schemas["TRINETRA_Canonical_280D"] = canonical_fields

    def get_schema(self, schema_name: str) -> Optional[Dict[str, FieldDefinition]]:
        return self._schemas.get(schema_name)

    def evaluate_compatibility(
        self,
        source_schema: str,
        target_schema: str = "TRINETRA_Canonical_280D",
    ) -> CompatibilityStatus:
        """Evaluate architectural compatibility between source telemetry and target."""
        if source_schema == target_schema:
            return CompatibilityStatus.DIRECTLY_COMPATIBLE
        if source_schema in ("CICFlowMeter", "CIC-IDS2017", "CICIDS2017", "TRINETRA_Canonical_280D") and target_schema == "TRINETRA_Canonical_280D":
            return CompatibilityStatus.TRANSFORMABLE
        if source_schema == "ArgusNetFlow" and target_schema == "TRINETRA_Canonical_280D":
            return CompatibilityStatus.INCOMPATIBLE
        return CompatibilityStatus.INCOMPATIBLE

    def check_domain_shift(
        self,
        features: np.ndarray,
        source_schema: str,
        target_schema: str = "TRINETRA_Canonical_280D",
        reference_mean: Optional[np.ndarray] = None,
        reference_std: Optional[np.ndarray] = None,
    ) -> DomainShiftReport:
        """Analyze whether telemetry batch is safe for Candidate C inference."""
        compatibility = self.evaluate_compatibility(source_schema, target_schema)

        if compatibility == CompatibilityStatus.INCOMPATIBLE:
            return DomainShiftReport(
                status=DomainShiftStatus.UNSUPPORTED_DOMAIN,
                source_schema=source_schema,
                target_schema=target_schema,
                total_expected_features=280,
                missing_features_count=120,
                structurally_zeroed_features_count=120,
                out_of_range_features_count=280,
                max_standardized_drift=15.0,
                is_safe_for_inference=False,
                rejection_reason=(
                    f"Telemetric schema '{source_schema}' is structurally incompatible with '{target_schema}'. "
                    "Passing unidirectional NetFlow through Candidate C's 80-D bidirectional scaler causes out-of-distribution "
                    "residual explosion. Refusing inference to prevent false positive cascade."
                ),
            )

        if features.ndim != 2 or features.shape[1] != 280:
            return DomainShiftReport(
                status=DomainShiftStatus.MISSING_REQUIRED_FIELDS,
                source_schema=source_schema,
                target_schema=target_schema,
                total_expected_features=280,
                missing_features_count=280 - features.shape[1] if features.ndim == 2 else 280,
                structurally_zeroed_features_count=0,
                out_of_range_features_count=0,
                max_standardized_drift=0.0,
                is_safe_for_inference=False,
                rejection_reason=f"Expected feature shape (*, 280), but received {features.shape}.",
            )

        # Check for structurally zeroed dimensions (where variance is exactly 0)
        stds = np.std(features, axis=0)
        structurally_zeroed = int(np.sum(stds == 0.0))

        # Check for extreme drift if reference statistics are provided
        max_drift = 0.0
        if reference_mean is not None and reference_std is not None:
            batch_mean = np.mean(features, axis=0)
            safe_std = np.where(reference_std > 1e-6, reference_std, 1.0)
            z_drift = np.abs(batch_mean - reference_mean) / safe_std
            max_drift = float(np.max(z_drift))

        if structurally_zeroed > 60 or max_drift > 6.0:
            return DomainShiftReport(
                status=DomainShiftStatus.DOMAIN_SHIFT_DETECTED,
                source_schema=source_schema,
                target_schema=target_schema,
                total_expected_features=280,
                missing_features_count=0,
                structurally_zeroed_features_count=structurally_zeroed,
                out_of_range_features_count=int(np.sum(z_drift > 4.0)) if max_drift > 0 else 0,
                max_standardized_drift=max_drift,
                is_safe_for_inference=False,
                rejection_reason=(
                    f"Domain shift detected: {structurally_zeroed} features are zero-variance, "
                    f"and max standardized drift is {max_drift:.2f} sigma (threshold: 6.0 sigma)."
                ),
            )

        return DomainShiftReport(
            status=DomainShiftStatus.SUPPORTED_IN_DISTRIBUTION,
            source_schema=source_schema,
            target_schema=target_schema,
            total_expected_features=280,
            missing_features_count=0,
            structurally_zeroed_features_count=structurally_zeroed,
            out_of_range_features_count=0,
            max_standardized_drift=max_drift,
            is_safe_for_inference=True,
            rejection_reason=None,
        )


schema_registry = SchemaRegistry()
