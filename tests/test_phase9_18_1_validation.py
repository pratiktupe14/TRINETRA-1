"""Independent regression tests for Phase 9.18.1 scientific validation."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shield_rca.v3.model_governance.registry_and_lineage import validate_sbom_export, verify_protected_artifacts


def test_phase9_18_1_jsonschema_no_deprecation_and_sbom() -> None:
    import warnings
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        res = validate_sbom_export(
            {"bomFormat": "CycloneDX", "specVersion": "1.5", "components": [{"name": "numpy", "version": "2.0"}]},
            "cyclonedx",
        )
    dep = [w for w in caught if issubclass(w.category, DeprecationWarning) and "jsonschema" in str(w.message)]
    assert len(dep) == 0
    assert res["jsonschema_contract_valid"] is True
    assert res["structural_valid"] is True


def test_phase9_18_1_artifacts_and_manifests() -> None:
    prot = verify_protected_artifacts()
    assert prot["ok"] is True and prot["matched"] == 9
    m_path = Path(r"D:\TRINETRA\research\v3\phase9_18_1\manifests\phase9_18_1_results.json")
    assert m_path.exists()
    m = json.loads(m_path.read_text(encoding="utf-8"))
    assert m["model_inventory_summary"]["total_registered"] == 68
    assert m["rv_counts"].get("FAIL", 0) == 0
    assert m["figures_generated"] >= 14
    assert m["ridge_reload_audit"]["joblib_roundtrip_max_abs_diff"] == 0.0
    assert m["ridge_reload_audit"]["historical_artifact_modified"] is False
    # Intervention honesty
    iv = json.loads(Path(r"D:\TRINETRA\research\v3\phase9_18_1\interventions\dataset_08_09_audit.json").read_text(encoding="utf-8"))
    assert iv["08_defensive_intervention"]["total_rows"] == 17959
    assert iv["09_recovery_outcome"]["total_rows"] == 13866
    assert iv["08_defensive_intervention"]["operational_records"] == 0
    assert iv["action_conditioned_eligibility"] == "INSUFFICIENT_INTERVENTION_EVIDENCE"
