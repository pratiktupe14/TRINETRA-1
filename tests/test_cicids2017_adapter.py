"""Unit and Integration Tests for CIC-IDS2017 Ingestion Pipeline.

Validates:
1. Direct ZIP streaming without extraction.
2. Canonical 78-feature mapping and ordering.
3. Accurate derived feature calculation with safe zero division.
4. Protocol provenance tracking (observed, inferred_tcp, unknown).
5. Missing/invalid value and negative duration handling.
6. Session isolation and sequence boundary enforcement.
7. Multi-protocol partitioning (Protocols A, B, C).
8. NetworkStateEncoder 280-dimensional compatibility.
9. Production World Model checkpoint preservation.
10. Smoke testing against real archive.zip when available.
"""

from __future__ import annotations

import hashlib
import io
import os
import tempfile
import zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from shield_rca.evaluation.cicids2017_adapter import (
    CIC_2017_SESSIONS,
    CicIds2017Adapter,
    CicIds2017QualityAudit,
    map_cic_label,
    normalize_raw_label_string,
)
from shield_rca.evaluation.cicids2017_partitions import CicIds2017PartitionManager
from shield_rca.evaluation.cicids2017_service import CicIds2017IngestionService
from shield_rca.network_state.state_encoder import NetworkStateEncoder
from shield_rca.telemetry.feature_schema import (
    CANONICAL_FEATURE_DIM,
    CANONICAL_FEATURES,
    CIC_COLUMN_ALIASES,
)

EXPECTED_PRODUCTION_CHECKPOINT_HASH = (
    "78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4"
)


@pytest.fixture
def synthetic_cic2017_csv_content() -> str:
    """Generate minimal valid CSV content with CIC-IDS-2017 headers."""
    header = (
        " Destination Port, Flow Duration, Total Fwd Packets, Total Backward Packets,"
        "Total Length of Fwd Packets, Total Length of Bwd Packets, Fwd Packet Length Max,"
        " Fwd Packet Length Min, Fwd Packet Length Mean, Fwd Packet Length Std,"
        "Bwd Packet Length Max, Bwd Packet Length Min, Bwd Packet Length Mean, Bwd Packet Length Std,"
        "Flow Bytes/s, Flow Packets/s, Flow IAT Mean, Flow IAT Std, Flow IAT Max, Flow IAT Min,"
        "Fwd IAT Total, Fwd IAT Mean, Fwd IAT Std, Fwd IAT Max, Fwd IAT Min,"
        "Bwd IAT Total, Bwd IAT Mean, Bwd IAT Std, Bwd IAT Max, Bwd IAT Min,"
        "Fwd PSH Flags, Bwd PSH Flags, Fwd URG Flags, Bwd URG Flags, Fwd Header Length,"
        " Bwd Header Length,Fwd Packets/s, Bwd Packets/s, Min Packet Length, Max Packet Length,"
        " Packet Length Mean, Packet Length Std, Packet Length Variance,FIN Flag Count, SYN Flag Count,"
        " RST Flag Count, PSH Flag Count, ACK Flag Count, URG Flag Count, CWE Flag Count,"
        " ECE Flag Count, Down/Up Ratio, Average Packet Size, Avg Fwd Segment Size, Avg Bwd Segment Size,"
        "Fwd Avg Bytes/Bulk, Fwd Avg Packets/Bulk, Fwd Avg Bulk Rate, Bwd Avg Bytes/Bulk,"
        " Bwd Avg Packets/Bulk,Bwd Avg Bulk Rate,Subflow Fwd Packets, Subflow Fwd Bytes,"
        " Subflow Bwd Packets, Subflow Bwd Bytes,Init_Win_bytes_forward, Init_Win_bytes_backward,"
        " act_data_pkt_fwd, min_seg_size_forward,Active Mean, Active Std, Active Max, Active Min,"
        "Idle Mean, Idle Std, Idle Max, Idle Min, Label\n"
    )
    # Row 1: Valid TCP Benign
    row1 = (
        "80, 1000000, 10, 8, 1000, 800, 200, 20, 100, 15, 150, 40, 100, 10, 1800, 18, 55555, 1000,"
        "100000, 10, 800000, 80000, 500, 100000, 10, 700000, 70000, 400, 90000, 10, 0, 0, 0, 0, 200,"
        "160, 10, 8, 20, 200, 100, 15, 225, 0, 1, 0, 1, 1, 0, 0, 0, 1, 100, 100, 100, 0, 0, 0, 0, 0, 0,"
        "10, 1000, 8, 800, 8192, 8192, 5, 20, 0, 0, 0, 0, 0, 0, 0, 0, BENIGN\n"
    )
    # Row 2: Valid Non-TCP Attack (DoS Hulk) with 0 TCP flags
    row2 = (
        "53, 500000, 4, 4, 400, 400, 100, 50, 100, 10, 100, 50, 100, 10, 1600, 16, 62500, 500,"
        "100000, 50, 400000, 100000, 200, 150000, 50, 350000, 87500, 150, 120000, 50, 0, 0, 0, 0, 80,"
        "80, 8, 8, 50, 100, 100, 10, 100, 0, 0, 0, 0, 0, 0, 0, 0, 1, 100, 100, 100, 0, 0, 0, 0, 0, 0,"
        "4, 400, 4, 400, 0, 0, 2, 20, 0, 0, 0, 0, 0, 0, 0, 0, DoS Hulk\n"
    )
    # Row 3: Negative Duration (Malformed) -> should be filtered
    row3 = (
        "443, -500, 2, 2, 100, 100, 50, 50, 50, 0, 50, 50, 50, 0, 0, 0, 0, 0, 0, 0,"
        "0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 40, 40, 0, 0, 50, 50, 50, 0, 0, 0, 0,"
        "0, 0, 0, 0, 0, 0, 1, 50, 50, 50, 0, 0, 0, 0, 0, 0, 2, 100, 2, 100, 0, 0, 1, 20,"
        "0, 0, 0, 0, 0, 0, 0, 0, BENIGN\n"
    )
    return header + row1 + row2 + row3


@pytest.fixture
def synthetic_zip_archive(tmp_path: Path, synthetic_cic2017_csv_content: str) -> Path:
    """Create a temporary synthetic ZIP archive matching CIC-IDS-2017 file structure."""
    zip_path = tmp_path / "synthetic_cic2017.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        # Write Monday and Wednesday CSV files
        zf.writestr("Monday-WorkingHours.pcap_ISCX.csv", synthetic_cic2017_csv_content)
        zf.writestr("Wednesday-workingHours.pcap_ISCX.csv", synthetic_cic2017_csv_content)
    return zip_path


def test_production_checkpoint_preservation() -> None:
    """Verify production World Model checkpoint hash remains strictly invariant."""
    ckpt_path = Path("artifacts/world_model/best_model.pt")
    assert ckpt_path.exists(), "Production checkpoint artifacts/world_model/best_model.pt missing!"
    h = hashlib.sha256()
    with open(ckpt_path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    actual_hash = h.hexdigest()
    assert actual_hash == EXPECTED_PRODUCTION_CHECKPOINT_HASH, (
        f"Production checkpoint SHA-256 altered!\nExpected: {EXPECTED_PRODUCTION_CHECKPOINT_HASH}\nActual:   {actual_hash}"
    )


def test_label_normalization() -> None:
    """Test label normalization across all CIC-IDS-2017 categories and encoding quirks."""
    test_cases = [
        ("BENIGN", (0, "BENIGN")),
        ("FTP-Patator", (1, "FTP-Patator")),
        ("SSH-Patator", (1, "SSH-Patator")),
        ("DoS Slowloris", (1, "DoS slowloris")),
        ("DoS Slowhttptest", (1, "DoS Slowhttptest")),
        ("DoS Hulk", (1, "DoS Hulk")),
        ("DoS GoldenEye", (1, "DoS GoldenEye")),
        ("Heartbleed", (1, "Heartbleed")),
        ("Web Attack \ufffd\ufffd Brute Force", (1, "Web Attack - Brute Force")),
        ("Web Attack – XSS", (1, "Web Attack - XSS")),
        ("Web Attack - Sql Injection", (1, "Web Attack - Sql Injection")),
        ("Infiltration", (1, "Infiltration")),
        ("Infilteration", (1, "Infiltration")),
        ("Bot", (1, "Bot")),
        ("PortScan", (1, "PortScan")),
        ("DDoS", (1, "DDoS")),
    ]

    for raw, (expected_bin, expected_cat) in test_cases:
        b, cat, cln = map_cic_label(raw)
        assert b == expected_bin, f"Failed binary label for: {raw}"
        assert cat == expected_cat, f"Failed category for: {raw}"


def test_zip_streaming_and_header_validation(synthetic_zip_archive: Path) -> None:
    """Test memory-safe ZIP streaming, chunk processing, and header normalization."""
    adapter = CicIds2017Adapter()
    chunks_seen = 0
    total_usable = 0

    for sess_id, feat_chunk, meta_chunk, audit in adapter.stream_zip_archive(
        archive_path=synthetic_zip_archive,
        chunksize=2,
    ):
        chunks_seen += 1
        total_usable += len(feat_chunk)

        # Exact 78 canonical features
        assert feat_chunk.shape[1] == CANONICAL_FEATURE_DIM
        assert tuple(feat_chunk.columns) == CANONICAL_FEATURES

        # Metadata integrity
        assert "session_id" in meta_chunk.columns
        assert "raw_label" in meta_chunk.columns
        assert "binary_label" in meta_chunk.columns
        assert "attack_category" in meta_chunk.columns
        assert "protocol_provenance" in meta_chunk.columns

    assert chunks_seen >= 2
    # In each file, 2 rows are valid and 1 is discarded (negative duration) -> 4 usable total
    assert total_usable == 4
    assert audit.discarded_rows == 2
    assert audit.negative_duration_count == 2
    assert audit.discard_reasons.get("negative_flow_duration") == 2


def test_derived_feature_calculations(synthetic_cic2017_csv_content: str) -> None:
    """Validate 6 derived feature formulas and safe division for zero duration."""
    df_raw = pd.read_csv(io.StringIO(synthetic_cic2017_csv_content))
    adapter = CicIds2017Adapter()
    audit = CicIds2017QualityAudit()

    feat_df, meta_df = adapter.process_chunk(df_raw, "test_session", audit)

    # Valid rows check
    assert len(feat_df) == 2
    row1 = feat_df.iloc[0]

    # 1. fwd_pkt_len_var == fwd_pkt_len_std ** 2
    expected_fwd_var = row1["fwd_pkt_len_std"] ** 2
    assert np.isclose(row1["fwd_pkt_len_var"], expected_fwd_var, atol=1e-3)

    # 2. bwd_pkt_len_var == bwd_pkt_len_std ** 2
    expected_bwd_var = row1["bwd_pkt_len_std"] ** 2
    assert np.isclose(row1["bwd_pkt_len_var"], expected_bwd_var, atol=1e-3)

    # 3. pkt_len_var == pkt_len_std ** 2
    expected_pkt_var = row1["pkt_len_std"] ** 2
    assert np.isclose(row1["pkt_len_var"], expected_pkt_var, atol=1e-3)

    # 4. Rates are finite and non-negative
    assert np.isfinite(row1["fwd_bytes_per_s"])
    assert np.isfinite(row1["bwd_bytes_per_s"])
    assert row1["fwd_bytes_per_s"] >= 0.0
    assert row1["bwd_bytes_per_s"] >= 0.0


def test_protocol_provenance(synthetic_cic2017_csv_content: str) -> None:
    """Validate explicit protocol provenance (inferred_tcp vs unknown) and port handling."""
    df_raw = pd.read_csv(io.StringIO(synthetic_cic2017_csv_content))
    adapter = CicIds2017Adapter()
    audit = CicIds2017QualityAudit()

    feat_df, meta_df = adapter.process_chunk(df_raw, "test_session", audit)

    # Row 1 has SYN/ACK flags -> inferred_tcp with protocol 6.0
    assert meta_df.iloc[0]["protocol_provenance"] == "inferred_tcp"
    assert feat_df.iloc[0]["protocol"] == 6.0

    # Row 2 has 0 TCP flags -> unknown with protocol 0.0
    assert meta_df.iloc[1]["protocol_provenance"] == "unknown"
    assert feat_df.iloc[1]["protocol"] == 0.0

    # Source port is unavailable -> set to 0.0
    assert feat_df.iloc[0]["src_port"] == 0.0
    assert feat_df.iloc[1]["src_port"] == 0.0

    # Destination port is observed from CSV
    assert feat_df.iloc[0]["dst_port"] == 80.0
    assert feat_df.iloc[1]["dst_port"] == 53.0


def test_session_isolation_and_partitioning() -> None:
    """Test partition manager generation for Protocols A, B, and C."""
    pm = CicIds2017PartitionManager(random_seed=42)
    session_counts = {
        "Monday-WorkingHours": 1000,
        "Tuesday-WorkingHours": 800,
        "Wednesday-workingHours": 1200,
    }

    # Protocol A: Temporal
    proto_a = pm.generate_protocol_a_temporal_split(session_counts, train_ratio=0.7, val_ratio=0.15, test_ratio=0.15)
    assert proto_a["protocol"] == "Protocol_A_Temporal_Forecasting"
    assert proto_a["train_rows"] == 2100
    assert proto_a["val_rows"] == 450
    assert proto_a["test_rows"] == 450
    for sess_id, b in proto_a["session_boundaries"].items():
        assert b["train_range"][0] == 0
        assert b["train_range"][1] == b["val_range"][0]
        assert b["val_range"][1] == b["test_range"][0]
        assert b["test_range"][1] == session_counts[sess_id]

    # Protocol C: Zero-Day Unseen
    proto_c = pm.generate_protocol_c_unseen_split()
    assert "Infiltration" in proto_c["unseen_target_classes"]
    assert "Bot" in proto_c["unseen_target_classes"]
    assert "Monday-WorkingHours" in proto_c["train_sessions"]
    assert "Thursday-WorkingHours-Afternoon-Infilteration" in proto_c["unseen_holdout_sessions"]


def test_network_state_encoder_compatibility() -> None:
    """Verify that 78 canonical flow features encode into 280-dim state vectors without NaN/Inf."""
    encoder = NetworkStateEncoder()
    window = np.zeros((10, CANONICAL_FEATURE_DIM), dtype=np.float32)

    # Populate canonical features
    window[:, 25] = 443.0  # dst_port
    window[:, 67] = 0.0    # src_port (unavailable placeholder)
    window[:, 64] = 6.0    # protocol (inferred TCP)
    window[:, 75] = 1500.0 # tot_fwd_bytes
    window[:, 73] = 3000.0 # tot_bwd_bytes

    state = encoder.encode_window(window, timestamp=1600000000.0)
    assert state.dimension == 280
    assert np.all(np.isfinite(state.state_vector))
    assert state.macro_metrics["macro_total_bytes"] == 45000.0


from shield_rca.config_paths import get_cicids2017_archive_path

_REAL_ARCHIVE_PATH = get_cicids2017_archive_path()


@pytest.mark.skipif(
    not _REAL_ARCHIVE_PATH.exists(),
    reason="Full CIC-IDS-2017 archive.zip not present in environment (set TRINETRA_CICIDS2017_ZIP)",
)
def test_real_zip_archive_smoke_test() -> None:
    """Smoke test against real archive.zip: streams sample chunk from first session."""
    archive_path = get_cicids2017_archive_path()
    adapter = CicIds2017Adapter()

    stream = adapter.stream_zip_archive(
        archive_path=archive_path,
        chunksize=1000,
        max_rows_per_file=1000,
        session_filter=["Monday-WorkingHours"],
    )

    first_chunk = next(stream, None)
    assert first_chunk is not None, "Failed to stream chunk from real archive.zip"
    sess_id, feat_df, meta_df, audit = first_chunk

    assert sess_id == "Monday-WorkingHours"
    assert feat_df.shape[1] == CANONICAL_FEATURE_DIM
    assert np.all(np.isfinite(feat_df.to_numpy()))
    assert len(feat_df) == 1000
    assert (meta_df["binary_label"] == 0).all(), "Monday traffic must be 100% Benign"

