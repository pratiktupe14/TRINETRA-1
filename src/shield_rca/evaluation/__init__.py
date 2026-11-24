"""CyberHeal AI / TRINETRA Evaluation Package.

Multi-class metrics, SIH classification benchmarks, baseline models,
and unseen attack generalization frameworks.
"""

from .cicids2017_adapter import (
    CIC_2017_LABEL_MAPPING,
    CIC_2017_SESSIONS,
    CicIds2017Adapter,
    CicIds2017QualityAudit,
)
from .cicids2017_partitions import CicIds2017PartitionManager
from .cicids2017_service import CicIds2017IngestionService
from .dataset_adapters import (
    DataQualityReport,
    DatasetAdapter,
    DatasetProvenance,
    CicIds2018Adapter,
    Ctu13Adapter,
    get_dataset_adapter,
)
from .logistic_baseline import (
    ClassificationMetricsReport,
    LogisticBaselineConfig,
    LogisticRegressionBaseline,
    generate_synthetic_classification_dataset,
)
from .metrics import compute_multiclass_metrics
from .real_data_benchmark import (
    RealDataBenchmarkRunner,
    discover_dataset,
)
from .unseen_attack import (
    UnseenAttackConfig,
    UnseenAttackDataset,
    UnseenAttackEvaluator,
    UnseenExperimentResult,
    generate_synthetic_unseen_attack_dataset,
)

__all__ = [
    "compute_multiclass_metrics",
    "LogisticBaselineConfig",
    "ClassificationMetricsReport",
    "LogisticRegressionBaseline",
    "generate_synthetic_classification_dataset",
    "UnseenAttackConfig",
    "UnseenAttackDataset",
    "UnseenAttackEvaluator",
    "UnseenExperimentResult",
    "generate_synthetic_unseen_attack_dataset",
    # Real-Data Benchmark (Phase 9 & Phase 1)
    "DatasetAdapter",
    "CicIds2017Adapter",
    "CicIds2017IngestionService",
    "CicIds2017PartitionManager",
    "CicIds2018Adapter",
    "Ctu13Adapter",
    "get_dataset_adapter",
    "DataQualityReport",
    "DatasetProvenance",
    "RealDataBenchmarkRunner",
    "discover_dataset",
    # Clean Evaluation Harness (Phase 3.2)
    "TelemetryDataset",
    "EvaluationGroundTruth",
    "CleanDatasetLoader",
    "SchemaRegistry",
    "schema_registry",
    "CompatibilityStatus",
    "DomainShiftStatus",
    "DomainShiftReport",
    "SchemaValidator",
    "ValidationError",
    "SplitManager",
    "DatasetSplit",
    "CleanFeaturePipeline",
    "ThresholdManager",
    "ThresholdRecord",
    "CleanInferenceRunner",
    "InferencePredictions",
    "MetricEngine",
    "MetricReport",
    "DataManifestBuilder",
    "EvaluationReporter",
]

# Phase 3.2 Clean Evaluation Harness Exports
from .data_manifest import DataManifestBuilder
from .dataset_loader import CleanDatasetLoader, EvaluationGroundTruth, TelemetryDataset
from .evaluation_reporter import EvaluationReporter
from .feature_pipeline import CleanFeaturePipeline
from .inference_runner import CleanInferenceRunner, InferencePredictions
from .metric_engine import MetricEngine, MetricReport
from .schema_registry import (
    CompatibilityStatus,
    DomainShiftReport,
    DomainShiftStatus,
    SchemaRegistry,
    schema_registry,
)
from .schema_validator import SchemaValidator, ValidationError
from .split_manager import DatasetSplit, SplitManager
from .threshold_manager import ThresholdManager, ThresholdRecord

