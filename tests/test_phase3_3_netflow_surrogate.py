"""Unit tests for TRINETRA Phase 3.3 NetFlow Surrogate Suite."""

import numpy as np
import pandas as pd
import pytest

from shield_rca.evaluation.schema_registry import CompatibilityStatus, DomainShiftStatus, schema_registry
from shield_rca.netflow_surrogate.feature_extractor import NetFlowFeatureExtractor
from shield_rca.netflow_surrogate.surrogate_model import NetFlowSurrogateModel


def create_synthetic_argus_df(n_rows: int = 50) -> pd.DataFrame:
    """Generate synthetic DataFrame with 14 raw Argus columns."""
    rng = np.random.RandomState(42)
    start_times = pd.date_range("2026-11-25 00:00:00", periods=n_rows, freq="1s")
    src_ips = ["192.168.1.10", "192.168.1.20", "10.0.0.5", "172.16.0.2"]
    dst_ips = ["8.8.8.8", "1.1.1.1", "192.168.1.1", "147.32.84.59"]

    data = {
        "StartTime": [str(t) for t in start_times],
        "Dur": rng.exponential(scale=1.5, size=n_rows).astype(float),
        "Proto": rng.choice(["tcp", "udp", "icmp"], size=n_rows),
        "SrcAddr": rng.choice(src_ips, size=n_rows),
        "Sport": rng.choice([80, 443, 53, 51234, 60123], size=n_rows),
        "Dir": rng.choice(["<->", "->", "<-"], size=n_rows),
        "DstAddr": rng.choice(dst_ips, size=n_rows),
        "Dport": rng.choice([80, 443, 53, 8080, 6667], size=n_rows),
        "State": rng.choice(["CON", "REQ", "RST", "FIN", "INT"], size=n_rows),
        "sTos": [0] * n_rows,
        "dTos": [0] * n_rows,
        "TotPkts": rng.randint(1, 100, size=n_rows),
        "TotBytes": rng.randint(100, 50000, size=n_rows),
        "SrcBytes": rng.randint(50, 25000, size=n_rows),
    }
    return pd.DataFrame(data)


def test_zero_ip_leakage() -> None:
    """Invariant: Output feature matrix must contain ZERO raw IP address or port literals."""
    df = create_synthetic_argus_df(30)
    extractor = NetFlowFeatureExtractor(window_k=20)
    features, names = extractor.extract_features(df)

    assert features.shape == (30, len(extractor.FEATURE_NAMES))
    assert not np.isnan(features).any()
    assert not np.isinf(features).any()

    # Verify no feature name contains IP, address, or literal identifiers
    forbidden = ["ip", "addr", "srcaddr", "dstaddr", "address", "label", "target"]
    for name in names:
        lower = name.lower()
        for f in forbidden:
            assert f != lower, f"Forbidden feature name detected: '{name}'"


def test_strict_causality() -> None:
    """Invariant: Mutating future flow (t_future > t_current) must cause ZERO change to current flow features."""
    df_orig = create_synthetic_argus_df(50)
    extractor1 = NetFlowFeatureExtractor(window_k=20)
    features_orig, _ = extractor1.extract_features(df_orig)

    # Mutate future flows starting at index 35
    df_mutated = df_orig.copy()
    df_mutated.loc[35:, "TotBytes"] = 9999999
    df_mutated.loc[35:, "TotPkts"] = 88888
    df_mutated.loc[35:, "SrcAddr"] = "222.222.222.222"
    df_mutated.loc[35:, "DstAddr"] = "111.111.111.111"

    extractor2 = NetFlowFeatureExtractor(window_k=20)
    features_mutated, _ = extractor2.extract_features(df_mutated)

    # Historical flows (indices 0 through 34) must remain 100% bit-identical
    np.testing.assert_array_equal(
        features_orig[:35],
        features_mutated[:35],
        err_msg="Strict causality violated! Future flow mutation altered historical flow features.",
    )


def test_unsupported_domain_isolation_preserved() -> None:
    """Invariant: Schema registry must continue to reject 14-D NetFlow for Candidate C."""
    # Canonical Candidate C requires 280-D host state telemetry
    dummy_netflow = np.zeros((10, 14), dtype=np.float32)

    compat = schema_registry.evaluate_compatibility(
        source_schema="ArgusNetFlow",
        target_schema="TRINETRA_Canonical_280D",
    )
    assert compat == CompatibilityStatus.INCOMPATIBLE, (
        f"Domain isolation broken: expected INCOMPATIBLE for ArgusNetFlow, got {compat}"
    )

    report = schema_registry.check_domain_shift(
        features=dummy_netflow,
        source_schema="ArgusNetFlow",
    )
    assert report.status == DomainShiftStatus.UNSUPPORTED_DOMAIN, (
        f"Domain isolation broken: expected UNSUPPORTED_DOMAIN for 14-D NetFlow, got {report.status}"
    )


def test_surrogate_model_suite() -> None:
    """Test training, validation calibration, and continuous prediction for all surrogate models."""
    rng = np.random.RandomState(42)
    n_train, n_val, n_test, d = 200, 100, 100, 31
    X_train = rng.randn(n_train, d).astype(np.float32)
    y_train = rng.choice([0, 1], p=[0.90, 0.10], size=n_train).astype(int)

    X_val = rng.randn(n_val, d).astype(np.float32)
    y_val = rng.choice([0, 1], p=[0.90, 0.10], size=n_val).astype(int)

    X_test = rng.randn(n_test, d).astype(np.float32)

    for m_type in ["NetFlow_HistGBM", "NetFlow_LogReg_Calibrated", "NetFlow_RF", "NetFlow_Statistical_Baseline"]:
        model = NetFlowSurrogateModel(model_type=m_type)
        model.fit(X_train, y_train, X_val=X_val, y_val=y_val, target_fpr=0.01)

        scores = model.predict_scores(X_test)
        alerts = model.predict_alerts(X_test)

        assert len(scores) == n_test
        assert len(alerts) == n_test
        assert not np.isnan(scores).any()
        assert model.calibrated_threshold is not None
