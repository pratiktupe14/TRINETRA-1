"""Shared base types & enums for TRINETRA v3.0 data contracts."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict

from shield_rca.v3.core.version import CONTRACT_SCHEMA_VERSION


class EvidenceOrigin(str, Enum):
    OBSERVATIONAL = "OBSERVATIONAL"
    SIMULATED = "SIMULATED"
    CONTROLLED_FIXTURE = "CONTROLLED_FIXTURE"
    ISOLATED_VM = "ISOLATED_VM"
    AUTHORIZED_ENDPOINT = "AUTHORIZED_ENDPOINT"
    UNKNOWN = "UNKNOWN"


class V3ContractBase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    schema_version: str = CONTRACT_SCHEMA_VERSION
