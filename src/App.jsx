import React, { Suspense, lazy, useCallback, useEffect, useRef, useState } from 'react';
import AppShell from './components/layout/AppShell';
import CommandPalette from './components/layout/CommandPalette';
import NotificationDrawer from './components/layout/NotificationDrawer';
import ErrorBoundary from './components/ui/ErrorBoundary';
import { SkeletonCard, SkeletonTable } from './components/ui/Primitives';
import { API_BASE, apiFetch, WS_BASE } from './utils/api';
import { useSettings } from './context/SettingsContext';

const SocOverviewPage = lazy(() => import('./pages/SocOverviewPage'));
const NetworkMonitoringPage = lazy(() => import('./pages/NetworkMonitoringPage'));
const NetworkTopologyPage = lazy(() => import('./pages/NetworkTopologyPage'));
const TrafficReplayStudioPage = lazy(() => import('./pages/TrafficReplayStudioPage'));
const WorldModelPage = lazy(() => import('./pages/WorldModelPage'));
const ThreatIntelligencePage = lazy(() => import('./pages/ThreatIntelligencePage'));
const HostIntelligencePage = lazy(() => import('./pages/HostIntelligencePage'));
const IncidentManagementPage = lazy(() => import('./pages/IncidentManagementPage'));
const AgentCommandCentrePage = lazy(() => import('./pages/AgentCommandCentrePage'));
const GuardianSafetyPage = lazy(() => import('./pages/GuardianSafetyPage'));
const HumanApprovalsPage = lazy(() => import('./pages/HumanApprovalsPage'));
const ResponseVerificationPage = lazy(() => import('./pages/ResponseVerificationPage'));
const AnalyticsResearchPage = lazy(() => import('./pages/AnalyticsResearchPage'));
const SecurityEventExplorerPage = lazy(() => import('./pages/SecurityEventExplorerPage'));
const ReportsAuditPage = lazy(() => import('./pages/ReportsAuditPage'));
const NotificationsPage = lazy(() => import('./pages/NotificationsPage'));
const SystemHealthPage = lazy(() => import('./pages/SystemHealthPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const EndpointOverviewPage = lazy(() => import('./pages/endpoint/EndpointOverviewPage'));
const DeviceInventoryPage = lazy(() => import('./pages/endpoint/DeviceInventoryPage'));
const ProcessMonitoringPage = lazy(() => import('./pages/endpoint/ProcessMonitoringPage'));
const ServiceHealthPage = lazy(() => import('./pages/endpoint/ServiceHealthPage'));
const FileIntegrityPage = lazy(() => import('./pages/endpoint/FileIntegrityPage'));
const SecurityPosturePage = lazy(() => import('./pages/endpoint/SecurityPosturePage'));
const EndpointEventExplorerPage = lazy(() => import('./pages/endpoint/EndpointEventExplorerPage'));
const MalwareProtectionPage = lazy(() => import('./pages/malware/MalwareProtectionPage'));
const MalwareInvestigationPage = lazy(() => import('./pages/malware/MalwareInvestigationPage'));
const QuarantineCentrePage = lazy(() => import('./pages/malware/QuarantineCentrePage'));
const ScanHistoryPage = lazy(() => import('./pages/malware/ScanHistoryPage'));
const FirewallOverviewPage = lazy(() => import('./pages/firewall/FirewallOverviewPage'));
const FirewallRulesPage = lazy(() => import('./pages/firewall/FirewallRulesPage'));
const ConnectionIntelligencePage = lazy(() => import('./pages/firewall/ConnectionIntelligencePage'));
const DefensiveBlockingPage = lazy(() => import('./pages/firewall/DefensiveBlockingPage'));
const NetworkHealingPage = lazy(() => import('./pages/firewall/NetworkHealingPage'));
const FirewallAuditPage = lazy(() => import('./pages/firewall/FirewallAuditPage'));
const CodeSecurityOverviewPage = lazy(() => import('./pages/code_security/CodeSecurityOverviewPage'));
const RepositoryManagementPage = lazy(() => import('./pages/code_security/RepositoryManagementPage'));
const VulnerabilityExplorerPage = lazy(() => import('./pages/code_security/VulnerabilityExplorerPage'));
const DependencySecurityPage = lazy(() => import('./pages/code_security/DependencySecurityPage'));
const SecretDetectionPage = lazy(() => import('./pages/code_security/SecretDetectionPage'));
const AiCodeHealingPage = lazy(() => import('./pages/code_security/AiCodeHealingPage'));
const PatchReviewPage = lazy(() => import('./pages/code_security/PatchReviewPage'));
const CodeSecurityAuditPage = lazy(() => import('./pages/code_security/CodeSecurityAuditPage'));
const OsHealthDiagnosticsPage = lazy(() => import('./pages/system_recovery/OsHealthDiagnosticsPage'));
const ApplicationRecoveryPage = lazy(() => import('./pages/system_recovery/ApplicationRecoveryPage'));
const ServiceRecoveryPage = lazy(() => import('./pages/system_recovery/ServiceRecoveryPage'));
const SystemIntegrityConfigPage = lazy(() => import('./pages/system_recovery/SystemIntegrityConfigPage'));
const SystemHealingCentrePage = lazy(() => import('./pages/system_recovery/SystemHealingCentrePage'));
const RecoveryHistoryAuditPage = lazy(() => import('./pages/system_recovery/RecoveryHistoryAuditPage'));
const ManagedEndpointsPage = lazy(() => import('./pages/containment/ManagedEndpointsPage'));
const DeviceTrustContainmentPage = lazy(() => import('./pages/containment/DeviceTrustContainmentPage'));
const EndpointIsolationCentrePage = lazy(() => import('./pages/containment/EndpointIsolationCentrePage'));
const RecoveryReintegrationPage = lazy(() => import('./pages/containment/RecoveryReintegrationPage'));
const ContainmentHistoryAuditPage = lazy(() => import('./pages/containment/ContainmentHistoryAuditPage'));
const BackupOverviewPage = lazy(() => import('./pages/backup_recovery/BackupOverviewPage'));
const BackupManagementPage = lazy(() => import('./pages/backup_recovery/BackupManagementPage'));
const RansomwareIntelligencePage = lazy(() => import('./pages/backup_recovery/RansomwareIntelligencePage'));
const RecoveryPointExplorerPage = lazy(() => import('./pages/backup_recovery/RecoveryPointExplorerPage'));
const AutomatedDataRecoveryPage = lazy(() => import('./pages/backup_recovery/AutomatedDataRecoveryPage'));
const DisasterRecoveryAuditPage = lazy(() => import('./pages/backup_recovery/DisasterRecoveryAuditPage'));
const CyberDigitalTwinPage = lazy(() => import('./pages/action_world_model/CyberDigitalTwinPage'));
const ActionWorldModelPage = lazy(() => import('./pages/action_world_model/ActionWorldModelPage'));
const DefensiveActionSimulatorPage = lazy(() => import('./pages/action_world_model/DefensiveActionSimulatorPage'));
const CounterfactualIntelligencePage = lazy(() => import('./pages/action_world_model/CounterfactualIntelligencePage'));
const PredictiveRecoveryPlanningPage = lazy(() => import('./pages/action_world_model/PredictiveRecoveryPlanningPage'));
const WorldModelResearchLabPage = lazy(() => import('./pages/action_world_model/WorldModelResearchLabPage'));
const ActionExperienceExplorerPage = lazy(() => import('./pages/action_world_model/ActionExperienceExplorerPage'));
const AutonomousDefenceCommandPage = lazy(() => import('./pages/cyberheal_v2/AutonomousDefenceCommandPage'));
const MultiAgentOrchestrationPage = lazy(() => import('./pages/cyberheal_v2/MultiAgentOrchestrationPage'));
const CrossDomainIncidentIntelPage = lazy(() => import('./pages/cyberheal_v2/CrossDomainIncidentIntelPage'));
const UnifiedResponsePlanningPage = lazy(() => import('./pages/cyberheal_v2/UnifiedResponsePlanningPage'));
const PredictiveActionAssessmentPage = lazy(() => import('./pages/cyberheal_v2/PredictiveActionAssessmentPage'));
const AutonomyGovernanceCentrePage = lazy(() => import('./pages/cyberheal_v2/AutonomyGovernanceCentrePage'));
const ControlledExecVerificationPage = lazy(() => import('./pages/cyberheal_v2/ControlledExecVerificationPage'));
const ReflectiveLearningAnalyticsPage = lazy(() => import('./pages/cyberheal_v2/ReflectiveLearningAnalyticsPage'));
const PlatformOverviewPage = lazy(() => import('./pages/foundation/PlatformOverviewPage'));
const DatasetRegistryPage = lazy(() => import('./pages/foundation/DatasetRegistryPage'));
const DatasetIntegrityPage = lazy(() => import('./pages/foundation/DatasetIntegrityPage'));
const ResourceMonitorPage = lazy(() => import('./pages/foundation/ResourceMonitorPage'));
const SystemCapabilitiesPage = lazy(() => import('./pages/foundation/SystemCapabilitiesPage'));
const ConfigurationReadinessPage = lazy(() => import('./pages/foundation/ConfigurationReadinessPage'));
const DatabaseOverviewPage = lazy(() => import('./pages/database/DatabaseOverviewPage'));
const DatabaseSchemaExplorerPage = lazy(() => import('./pages/database/DatabaseSchemaExplorerPage'));
const DatabaseHealthConnectionsPage = lazy(() => import('./pages/database/DatabaseHealthConnectionsPage'));
const DataIntegrityMigrationPage = lazy(() => import('./pages/database/DataIntegrityMigrationPage'));
const AnalyticalStoragePage = lazy(() => import('./pages/database/AnalyticalStoragePage'));
const DatabaseBackupRecoveryPage = lazy(() => import('./pages/database/DatabaseBackupRecoveryPage'));
const DataEngineeringOverviewPage = lazy(() => import('./pages/data_engineering/DataEngineeringOverviewPage'));
const DatasetProcessingCentrePage = lazy(() => import('./pages/data_engineering/DatasetProcessingCentrePage'));
const DeSchemaExplorerPage = lazy(() => import('./pages/data_engineering/DeSchemaExplorerPage'));
const DataQualityDashboardPage = lazy(() => import('./pages/data_engineering/DataQualityDashboardPage'));
const ParquetStorageExplorerPage = lazy(() => import('./pages/data_engineering/ParquetStorageExplorerPage'));
const FeatureEngineeringWorkspacePage = lazy(() => import('./pages/data_engineering/FeatureEngineeringWorkspacePage'));
const AnalyticalQueryExplorerPage = lazy(() => import('./pages/data_engineering/AnalyticalQueryExplorerPage'));
const ProcessingHistoryProvenancePage = lazy(() => import('./pages/data_engineering/ProcessingHistoryProvenancePage'));
const ProcessingWorkerMonitorPage = lazy(() => import('./pages/data_engineering/ProcessingWorkerMonitorPage'));
const SecurityKnowledgeNormalizationPage = lazy(() => import('./pages/data_engineering/SecurityKnowledgeNormalizationPage'));
const DataRelationshipExplorerPage = lazy(() => import('./pages/data_engineering/DataRelationshipExplorerPage'));
const DatasetLineageIntegrityPage = lazy(() => import('./pages/data_engineering/DatasetLineageIntegrityPage'));
const ViOverviewPage = lazy(() => import('./pages/vulnerability_intelligence/ViOverviewPage'));
const ViKnowledgeBasePage = lazy(() => import('./pages/vulnerability_intelligence/ViKnowledgeBasePage'));
const ViCveInvestigationPage = lazy(() => import('./pages/vulnerability_intelligence/ViCveInvestigationPage'));
const ViCvssIntelligencePage = lazy(() => import('./pages/vulnerability_intelligence/ViCvssIntelligencePage'));
const ViEpssIntelligencePage = lazy(() => import('./pages/vulnerability_intelligence/ViEpssIntelligencePage'));
const ViKevPage = lazy(() => import('./pages/vulnerability_intelligence/ViKevPage'));
const ViDependencyIntelPage = lazy(() => import('./pages/vulnerability_intelligence/ViDependencyIntelPage'));
const ViSbomInventoryPage = lazy(() => import('./pages/vulnerability_intelligence/ViSbomInventoryPage'));
const ViWeaknessIntelPage = lazy(() => import('./pages/vulnerability_intelligence/ViWeaknessIntelPage'));
const ViApplicabilityVexPage = lazy(() => import('./pages/vulnerability_intelligence/ViApplicabilityVexPage'));
const ViRiskPrioritizationPage = lazy(() => import('./pages/vulnerability_intelligence/ViRiskPrioritizationPage'));
const ViRemediationCentrePage = lazy(() => import('./pages/vulnerability_intelligence/ViRemediationCentrePage'));
const TiOverviewPage = lazy(() => import('./pages/threat_intelligence/TiOverviewPage'));
const TiKnowledgeGraphPage = lazy(() => import('./pages/threat_intelligence/TiKnowledgeGraphPage'));
const TiMitreAttackPage = lazy(() => import('./pages/threat_intelligence/TiMitreAttackPage'));
const TiMitreD3fendPage = lazy(() => import('./pages/threat_intelligence/TiMitreD3fendPage'));
const TiIndicatorIntelPage = lazy(() => import('./pages/threat_intelligence/TiIndicatorIntelPage'));
const TiMalwareMetadataPage = lazy(() => import('./pages/threat_intelligence/TiMalwareMetadataPage'));
const TiWeaknessPatternsPage = lazy(() => import('./pages/threat_intelligence/TiWeaknessPatternsPage'));
const TiEvidenceCorrelationPage = lazy(() => import('./pages/threat_intelligence/TiEvidenceCorrelationPage'));
const TiDefensiveCoveragePage = lazy(() => import('./pages/threat_intelligence/TiDefensiveCoveragePage'));
const TiTimelinePage = lazy(() => import('./pages/threat_intelligence/TiTimelinePage'));
const TiSourcesFreshnessPage = lazy(() => import('./pages/threat_intelligence/TiSourcesFreshnessPage'));
const TiProvenanceAuditPage = lazy(() => import('./pages/threat_intelligence/TiProvenanceAuditPage'));
const DeOverviewPage = lazy(() => import('./pages/detection_engineering/DeOverviewPage'));
const DeSourcesPage = lazy(() => import('./pages/detection_engineering/DeSourcesPage'));
const DeRuleCatalogPage = lazy(() => import('./pages/detection_engineering/DeRuleCatalogPage'));
const DeRuleDetailPage = lazy(() => import('./pages/detection_engineering/DeRuleDetailPage'));
const DeSigmaWorkbenchPage = lazy(() => import('./pages/detection_engineering/DeSigmaWorkbenchPage'));
const DeElasticWorkbenchPage = lazy(() => import('./pages/detection_engineering/DeElasticWorkbenchPage'));
const DeYaraWorkbenchPage = lazy(() => import('./pages/detection_engineering/DeYaraWorkbenchPage'));
const DeReplayStudioPage = lazy(() => import('./pages/detection_engineering/DeReplayStudioPage'));
const DeAlertsPage = lazy(() => import('./pages/detection_engineering/DeAlertsPage'));
const DeAlertDetailPage = lazy(() => import('./pages/detection_engineering/DeAlertDetailPage'));
const DeAttackCoveragePage = lazy(() => import('./pages/detection_engineering/DeAttackCoveragePage'));
const DeCoverageGapsPage = lazy(() => import('./pages/detection_engineering/DeCoverageGapsPage'));
const DeTuningSuppressionsPage = lazy(() => import('./pages/detection_engineering/DeTuningSuppressionsPage'));
const DeCyberHealBridgePage = lazy(() => import('./pages/detection_engineering/DeCyberHealBridgePage'));
const EpiCommandCentrePage = lazy(() => import('./pages/endpoint_intelligence/EpiCommandCentrePage'));
const EpiDeviceInventoryPage = lazy(() => import('./pages/endpoint_intelligence/EpiDeviceInventoryPage'));
const EpiResourceMonitorPage = lazy(() => import('./pages/endpoint_intelligence/EpiResourceMonitorPage'));
const EpiProcessIntelPage = lazy(() => import('./pages/endpoint_intelligence/EpiProcessIntelPage'));
const EpiServiceIntelPage = lazy(() => import('./pages/endpoint_intelligence/EpiServiceIntelPage'));
const EpiAppHealthPage = lazy(() => import('./pages/endpoint_intelligence/EpiAppHealthPage'));
const EpiWindowsEventsPage = lazy(() => import('./pages/endpoint_intelligence/EpiWindowsEventsPage'));
const EpiLinuxEventsPage = lazy(() => import('./pages/endpoint_intelligence/EpiLinuxEventsPage'));
const EpiFileIntegrityPage = lazy(() => import('./pages/endpoint_intelligence/EpiFileIntegrityPage'));
const EpiSoftwareInventoryPage = lazy(() => import('./pages/endpoint_intelligence/EpiSoftwareInventoryPage'));
const EpiSecurityPosturePage = lazy(() => import('./pages/endpoint_intelligence/EpiSecurityPosturePage'));
const EpiBehaviourAnomalyPage = lazy(() => import('./pages/endpoint_intelligence/EpiBehaviourAnomalyPage'));
const EpiTimelinePage = lazy(() => import('./pages/endpoint_intelligence/EpiTimelinePage'));
const EpiTelemetryGovernancePage = lazy(() => import('./pages/endpoint_intelligence/EpiTelemetryGovernancePage'));
const NetiCommandCentrePage = lazy(() => import('./pages/network_intelligence/NetiCommandCentrePage'));
const NetiSourceRegistryPage = lazy(() => import('./pages/network_intelligence/NetiSourceRegistryPage'));
const NetiAuthorizationsPage = lazy(() => import('./pages/network_intelligence/NetiAuthorizationsPage'));
const NetiFlowWindowsPage = lazy(() => import('./pages/network_intelligence/NetiFlowWindowsPage'));
const NetiDeviceInventoryPage = lazy(() => import('./pages/network_intelligence/NetiDeviceInventoryPage'));
const NetiTopologyPage = lazy(() => import('./pages/network_intelligence/NetiTopologyPage'));
const NetiDnsIntelligencePage = lazy(() => import('./pages/network_intelligence/NetiDnsIntelligencePage'));
const NetiHealthPage = lazy(() => import('./pages/network_intelligence/NetiHealthPage'));
const NetiBaselinesPage = lazy(() => import('./pages/network_intelligence/NetiBaselinesPage'));
const NetiAnomaliesPage = lazy(() => import('./pages/network_intelligence/NetiAnomaliesPage'));
const NetiRisksPage = lazy(() => import('./pages/network_intelligence/NetiRisksPage'));
const NetiCorrelationsPage = lazy(() => import('./pages/network_intelligence/NetiCorrelationsPage'));
const NetiDigitalTwinPage = lazy(() => import('./pages/network_intelligence/NetiDigitalTwinPage'));
const NetiReplayStudioPage = lazy(() => import('./pages/network_intelligence/NetiReplayStudioPage'));
const NetiCompatibilityPage = lazy(() => import('./pages/network_intelligence/NetiCompatibilityPage'));
const NetiCyberHealPage = lazy(() => import('./pages/network_intelligence/NetiCyberHealPage'));
const NetiUniversalViewerPage = lazy(() => import('./pages/network_intelligence/NetiUniversalViewerPage'));
const NetiPrivacyAuditPage = lazy(() => import('./pages/network_intelligence/NetiPrivacyAuditPage'));
const IdiCommandCentrePage = lazy(() => import('./pages/identity_intelligence/IdiCommandCentrePage'));
const IdiSourceRegistryPage = lazy(() => import('./pages/identity_intelligence/IdiSourceRegistryPage'));
const IdiInventoryPage = lazy(() => import('./pages/identity_intelligence/IdiInventoryPage'));
const IdiProfileEvidencePage = lazy(() => import('./pages/identity_intelligence/IdiProfileEvidencePage'));
const IdiAuthActivityPage = lazy(() => import('./pages/identity_intelligence/IdiAuthActivityPage'));
const IdiAuthHistoryPage = lazy(() => import('./pages/identity_intelligence/IdiAuthHistoryPage'));
const IdiSessionIntelPage = lazy(() => import('./pages/identity_intelligence/IdiSessionIntelPage'));
const IdiUebaPage = lazy(() => import('./pages/identity_intelligence/IdiUebaPage'));
const IdiAnomaliesPage = lazy(() => import('./pages/identity_intelligence/IdiAnomaliesPage'));
const IdiAccountHealthPage = lazy(() => import('./pages/identity_intelligence/IdiAccountHealthPage'));
const IdiPrivGovernancePage = lazy(() => import('./pages/identity_intelligence/IdiPrivGovernancePage'));
const IdiAccessReviewPage = lazy(() => import('./pages/identity_intelligence/IdiAccessReviewPage'));
const IdiMfaPosturePage = lazy(() => import('./pages/identity_intelligence/IdiMfaPosturePage'));
const IdiRiskAssessmentPage = lazy(() => import('./pages/identity_intelligence/IdiRiskAssessmentPage'));
const IdiRelationshipGraphPage = lazy(() => import('./pages/identity_intelligence/IdiRelationshipGraphPage'));
const IdiTimelinePage = lazy(() => import('./pages/identity_intelligence/IdiTimelinePage'));
const IdiEndpointCorrPage = lazy(() => import('./pages/identity_intelligence/IdiEndpointCorrPage'));
const IdiNetworkCorrPage = lazy(() => import('./pages/identity_intelligence/IdiNetworkCorrPage'));
const IdiDetectionCovPage = lazy(() => import('./pages/identity_intelligence/IdiDetectionCovPage'));
const IdiDigitalTwinPage = lazy(() => import('./pages/identity_intelligence/IdiDigitalTwinPage'));
const IdiReplayStudioPage = lazy(() => import('./pages/identity_intelligence/IdiReplayStudioPage'));
const IdiCyberHealAdvisoryPage = lazy(() => import('./pages/identity_intelligence/IdiCyberHealAdvisoryPage'));
const IdiPrivacyGovernancePage = lazy(() => import('./pages/identity_intelligence/IdiPrivacyGovernancePage'));
const IdiAuditReportsPage = lazy(() => import('./pages/identity_intelligence/IdiAuditReportsPage'));
const AiiCommandCentrePage = lazy(() => import('./pages/anomaly_intelligence/AiiCommandCentrePage'));
const AiiHardwarePage = lazy(() => import('./pages/anomaly_intelligence/AiiHardwarePage'));
const AiiDatasetsPage = lazy(() => import('./pages/anomaly_intelligence/AiiDatasetsPage'));
const AiiFeaturesPage = lazy(() => import('./pages/anomaly_intelligence/AiiFeaturesPage'));
const AiiLeakageAuditPage = lazy(() => import('./pages/anomaly_intelligence/AiiLeakageAuditPage'));
const AiiSplitsPage = lazy(() => import('./pages/anomaly_intelligence/AiiSplitsPage'));
const AiiStatBaselinesPage = lazy(() => import('./pages/anomaly_intelligence/AiiStatBaselinesPage'));
const AiiClassicalLabPage = lazy(() => import('./pages/anomaly_intelligence/AiiClassicalLabPage'));
const AiiDeepLearningLabPage = lazy(() => import('./pages/anomaly_intelligence/AiiDeepLearningLabPage'));
const AiiTemporalLabPage = lazy(() => import('./pages/anomaly_intelligence/AiiTemporalLabPage'));
const AiiTrainingJobsPage = lazy(() => import('./pages/anomaly_intelligence/AiiTrainingJobsPage'));
const AiiLossCurvesPage = lazy(() => import('./pages/anomaly_intelligence/AiiLossCurvesPage'));
const AiiModelRegistryPage = lazy(() => import('./pages/anomaly_intelligence/AiiModelRegistryPage'));
const AiiArchExplorerPage = lazy(() => import('./pages/anomaly_intelligence/AiiArchExplorerPage'));
const AiiComparisonPage = lazy(() => import('./pages/anomaly_intelligence/AiiComparisonPage'));
const AiiEvalDashboardPage = lazy(() => import('./pages/anomaly_intelligence/AiiEvalDashboardPage'));
const AiiConfusionMatrixPage = lazy(() => import('./pages/anomaly_intelligence/AiiConfusionMatrixPage'));
const AiiPrecisionRecallPage = lazy(() => import('./pages/anomaly_intelligence/AiiPrecisionRecallPage'));
const AiiCalibrationPage = lazy(() => import('./pages/anomaly_intelligence/AiiCalibrationPage'));
const AiiExplainabilityPage = lazy(() => import('./pages/anomaly_intelligence/AiiExplainabilityPage'));
const AiiUncertaintyPage = lazy(() => import('./pages/anomaly_intelligence/AiiUncertaintyPage'));
const AiiDriftMonitorPage = lazy(() => import('./pages/anomaly_intelligence/AiiDriftMonitorPage'));
const AiiEnsemblePage = lazy(() => import('./pages/anomaly_intelligence/AiiEnsemblePage'));
const AiiNetworkAnomalyPage = lazy(() => import('./pages/anomaly_intelligence/AiiNetworkAnomalyPage'));
const AiiEndpointAnomalyPage = lazy(() => import('./pages/anomaly_intelligence/AiiEndpointAnomalyPage'));
const AiiIdentityAnomalyPage = lazy(() => import('./pages/anomaly_intelligence/AiiIdentityAnomalyPage'));
const AiiShadowMonitorPage = lazy(() => import('./pages/anomaly_intelligence/AiiShadowMonitorPage'));
const AiiCyberHealAdvisoryPage = lazy(() => import('./pages/anomaly_intelligence/AiiCyberHealAdvisoryPage'));
const AiiGovernanceSafetyPage = lazy(() => import('./pages/anomaly_intelligence/AiiGovernanceSafetyPage'));
const AiiReportsAuditPage = lazy(() => import('./pages/anomaly_intelligence/AiiReportsAuditPage'));
const InciCommandCentrePage = lazy(() => import('./pages/incident_intelligence/InciCommandCentrePage'));
const InciSocOverviewPage = lazy(() => import('./pages/incident_intelligence/InciSocOverviewPage'));
const InciEvidenceExplorerPage = lazy(() => import('./pages/incident_intelligence/InciEvidenceExplorerPage'));
const InciSourceHealthPage = lazy(() => import('./pages/incident_intelligence/InciSourceHealthPage'));
const InciAlertCorrelationPage = lazy(() => import('./pages/incident_intelligence/InciAlertCorrelationPage'));
const InciIncidentQueuePage = lazy(() => import('./pages/incident_intelligence/InciIncidentQueuePage'));
const InciInvestigationPage = lazy(() => import('./pages/incident_intelligence/InciInvestigationPage'));
const InciDetailsEvidencePage = lazy(() => import('./pages/incident_intelligence/InciDetailsEvidencePage'));
const InciTimelinePage = lazy(() => import('./pages/incident_intelligence/InciTimelinePage'));
const InciRelGraphPage = lazy(() => import('./pages/incident_intelligence/InciRelGraphPage'));
const InciAffectedAssetsPage = lazy(() => import('./pages/incident_intelligence/InciAffectedAssetsPage'));
const InciIdentityImpactPage = lazy(() => import('./pages/incident_intelligence/InciIdentityImpactPage'));
const InciNetworkImpactPage = lazy(() => import('./pages/incident_intelligence/InciNetworkImpactPage'));
const InciEndpointImpactPage = lazy(() => import('./pages/incident_intelligence/InciEndpointImpactPage'));
const InciRootCausePage = lazy(() => import('./pages/incident_intelligence/InciRootCausePage'));
const InciRiskSeverityPage = lazy(() => import('./pages/incident_intelligence/InciRiskSeverityPage'));
const InciEvidenceConfidencePage = lazy(() => import('./pages/incident_intelligence/InciEvidenceConfidencePage'));
const InciCrossDomainPage = lazy(() => import('./pages/incident_intelligence/InciCrossDomainPage'));
const InciAiInvestigationPage = lazy(() => import('./pages/incident_intelligence/InciAiInvestigationPage'));
const InciCyberHealWorkflowPage = lazy(() => import('./pages/incident_intelligence/InciCyberHealWorkflowPage'));
const InciGuardianReviewPage = lazy(() => import('./pages/incident_intelligence/InciGuardianReviewPage'));
const InciResponsePlanningPage = lazy(() => import('./pages/incident_intelligence/InciResponsePlanningPage'));
const InciHumanReviewPage = lazy(() => import('./pages/incident_intelligence/InciHumanReviewPage'));
const InciDigitalTwinPage = lazy(() => import('./pages/incident_intelligence/InciDigitalTwinPage'));
const InciReplayStudioPage = lazy(() => import('./pages/incident_intelligence/InciReplayStudioPage'));
const InciVerificationPage = lazy(() => import('./pages/incident_intelligence/InciVerificationPage'));
const InciReflectiveLearningPage = lazy(() => import('./pages/incident_intelligence/InciReflectiveLearningPage'));
const InciReportsAuditPage = lazy(() => import('./pages/incident_intelligence/InciReportsAuditPage'));
const PwmOverviewPage = lazy(() => import('./pages/predictive_world_model/PwmOverviewPage'));
const PwmStateExplorerPage = lazy(() => import('./pages/predictive_world_model/PwmStateExplorerPage'));
const PwmFeatureInspectorPage = lazy(() => import('./pages/predictive_world_model/PwmFeatureInspectorPage'));
const PwmDatasetQualityPage = lazy(() => import('./pages/predictive_world_model/PwmDatasetQualityPage'));
const PwmSequenceStudioPage = lazy(() => import('./pages/predictive_world_model/PwmSequenceStudioPage'));
const PwmSplitsPage = lazy(() => import('./pages/predictive_world_model/PwmSplitsPage'));
const PwmLeakageAuditPage = lazy(() => import('./pages/predictive_world_model/PwmLeakageAuditPage'));
const PwmStatBaselinesPage = lazy(() => import('./pages/predictive_world_model/PwmStatBaselinesPage'));
const PwmRidgeResearchPage = lazy(() => import('./pages/predictive_world_model/PwmRidgeResearchPage'));
const PwmMultiHorizonPage = lazy(() => import('./pages/predictive_world_model/PwmMultiHorizonPage'));
const PwmExternalGenPage = lazy(() => import('./pages/predictive_world_model/PwmExternalGenPage'));
const PwmNeuralReadinessPage = lazy(() => import('./pages/predictive_world_model/PwmNeuralReadinessPage'));
const PwmEarlyWarningPage = lazy(() => import('./pages/predictive_world_model/PwmEarlyWarningPage'));
const PwmUncertaintyPage = lazy(() => import('./pages/predictive_world_model/PwmUncertaintyPage'));
const PwmAttributionPage = lazy(() => import('./pages/predictive_world_model/PwmAttributionPage'));
const PwmDigitalTwinPage = lazy(() => import('./pages/predictive_world_model/PwmDigitalTwinPage'));
const AcwmOverviewPage = lazy(() => import('./pages/action_world_model/AcwmOverviewPage'));
const AcwmRegistryDatasetsPage = lazy(() => import('./pages/action_world_model/AcwmRegistryDatasetsPage'));
const AcwmModelLeaderboardPage = lazy(() => import('./pages/action_world_model/AcwmModelLeaderboardPage'));
const AcwmCounterfactualPage = lazy(() => import('./pages/action_world_model/AcwmCounterfactualPage'));
const AcwmDecisionTwinPage = lazy(() => import('./pages/action_world_model/AcwmDecisionTwinPage'));
const AcwmExperimentsAuditPage = lazy(() => import('./pages/action_world_model/AcwmExperimentsAuditPage'));
const ChoOverviewPage = lazy(() => import('./pages/cyberheal_orchestration/ChoOverviewPage'));
const ChoAgentsPage = lazy(() => import('./pages/cyberheal_orchestration/ChoAgentsPage'));
const ChoWorkflowsPage = lazy(() => import('./pages/cyberheal_orchestration/ChoWorkflowsPage'));
const ChoMessagesPage = lazy(() => import('./pages/cyberheal_orchestration/ChoMessagesPage'));
const ChoLearningPage = lazy(() => import('./pages/cyberheal_orchestration/ChoLearningPage'));
const ChoExperimentsPage = lazy(() => import('./pages/cyberheal_orchestration/ChoExperimentsPage'));
const UpiOverviewPage = lazy(() => import('./pages/unified_predictive_intelligence/UpiOverviewPage'));
const UpiModelRegistryPage = lazy(() => import('./pages/unified_predictive_intelligence/UpiModelRegistryPage'));
const UpiDecisionPacketsPage = lazy(() => import('./pages/unified_predictive_intelligence/UpiDecisionPacketsPage'));
const UpiExperimentsPage = lazy(() => import('./pages/unified_predictive_intelligence/UpiExperimentsPage'));
const ArOverviewPage = lazy(() => import('./pages/application_recovery/ArOverviewPage'));
const ArAppsRuntimesPage = lazy(() => import('./pages/application_recovery/ArAppsRuntimesPage'));
const ArScenariosPage = lazy(() => import('./pages/application_recovery/ArScenariosPage'));
const ArDepsPredictivePage = lazy(() => import('./pages/application_recovery/ArDepsPredictivePage'));
const ArConfigValidatorPage = lazy(() => import('./pages/application_recovery/ArConfigValidatorPage'));
const ArSafetyGovernancePage = lazy(() => import('./pages/application_recovery/ArSafetyGovernancePage'));
const BdrCommandCentrePage = lazy(() => import('./pages/backup_disaster_recovery/BdrCommandCentrePage'));
const BdrSourcesReposPage = lazy(() => import('./pages/backup_disaster_recovery/BdrSourcesReposPage'));
const BdrBackupOpsPage = lazy(() => import('./pages/backup_disaster_recovery/BdrBackupOpsPage'));
const BdrRestoreLifecyclePage = lazy(() => import('./pages/backup_disaster_recovery/BdrRestoreLifecyclePage'));
const BdrRetentionCapacityPage = lazy(() => import('./pages/backup_disaster_recovery/BdrRetentionCapacityPage'));
const BdrResilienceTwinPage = lazy(() => import('./pages/backup_disaster_recovery/BdrResilienceTwinPage'));
const BdrExperimentsPage = lazy(() => import('./pages/backup_disaster_recovery/BdrExperimentsPage'));
const BdrAuditExportsPage = lazy(() => import('./pages/backup_disaster_recovery/BdrAuditExportsPage'));
const SciOverviewPage = lazy(() => import('./pages/source_code_intelligence/SciOverviewPage'));
const SciProjectsDepsPage = lazy(() => import('./pages/source_code_intelligence/SciProjectsDepsPage'));
const SciAdvisoriesCatalogPage = lazy(() => import('./pages/source_code_intelligence/SciAdvisoriesCatalogPage'));
const SciPatchStudioPage = lazy(() => import('./pages/source_code_intelligence/SciPatchStudioPage'));
const SciApprovalsLabPage = lazy(() => import('./pages/source_code_intelligence/SciApprovalsLabPage'));
const SciExperimentsPage = lazy(() => import('./pages/source_code_intelligence/SciExperimentsPage'));
const SciAuditExportsPage = lazy(() => import('./pages/source_code_intelligence/SciAuditExportsPage'));
const EprCommandCentrePage = lazy(() => import('./pages/endpoint_protection/EprCommandCentrePage'));
const EprProvidersPosturePage = lazy(() => import('./pages/endpoint_protection/EprProvidersPosturePage'));
const EprContainmentQuarantinePage = lazy(() => import('./pages/endpoint_protection/EprContainmentQuarantinePage'));
const EprDigitalTwinSimPage = lazy(() => import('./pages/endpoint_protection/EprDigitalTwinSimPage'));
const EprFalsePositivePage = lazy(() => import('./pages/endpoint_protection/EprFalsePositivePage'));
const EprExperimentsPage = lazy(() => import('./pages/endpoint_protection/EprExperimentsPage'));
const EprAuditExportsPage = lazy(() => import('./pages/endpoint_protection/EprAuditExportsPage'));
const IgvCommandCentrePage = lazy(() => import('./pages/identity_governance/IgvCommandCentrePage'));
const IgvProvidersImportPage = lazy(() => import('./pages/identity_governance/IgvProvidersImportPage'));
const IgvLifecycleMfaPage = lazy(() => import('./pages/identity_governance/IgvLifecycleMfaPage'));
const IgvCertificationsPage = lazy(() => import('./pages/identity_governance/IgvCertificationsPage'));
const IgvZeroTrustPage = lazy(() => import('./pages/identity_governance/IgvZeroTrustPage'));
const IgvExperimentsPage = lazy(() => import('./pages/identity_governance/IgvExperimentsPage'));
const IgvAuditExportsPage = lazy(() => import('./pages/identity_governance/IgvAuditExportsPage'));
const UdtCommandCentrePage = lazy(() => import('./pages/digital_twin/UdtCommandCentrePage'));
const UdtTopology2dPage = lazy(() => import('./pages/digital_twin/UdtTopology2dPage'));
const UdtTopology3dPage = lazy(() => import('./pages/digital_twin/UdtTopology3dPage'));
const UdtSnapshotsSimPage = lazy(() => import('./pages/digital_twin/UdtSnapshotsSimPage'));
const UdtRecoveryPredPage = lazy(() => import('./pages/digital_twin/UdtRecoveryPredPage'));
const UdtExperimentsPage = lazy(() => import('./pages/digital_twin/UdtExperimentsPage'));
const UdtAuditExportsPage = lazy(() => import('./pages/digital_twin/UdtAuditExportsPage'));
const MlgCommandCentrePage = lazy(() => import('./pages/model_governance/MlgCommandCentrePage'));
const MlgRegistryPage = lazy(() => import('./pages/model_governance/MlgRegistryPage'));
const MlgDataFeaturesPage = lazy(() => import('./pages/model_governance/MlgDataFeaturesPage'));
const MlgDriftEvalPage = lazy(() => import('./pages/model_governance/MlgDriftEvalPage'));
const MlgLearningFedPage = lazy(() => import('./pages/model_governance/MlgLearningFedPage'));
const MlgInterventionPage = lazy(() => import('./pages/model_governance/MlgInterventionPage'));
const MlgPromotionPage = lazy(() => import('./pages/model_governance/MlgPromotionPage'));
const MlgExperimentsAuditPage = lazy(() => import('./pages/model_governance/MlgExperimentsAuditPage'));
const LabCommandCentrePage = lazy(() => import('./pages/validation_lab/LabCommandCentrePage'));
const LabReadinessGuestsPage = lazy(() => import('./pages/validation_lab/LabReadinessGuestsPage'));
const LabFixtureStudioPage = lazy(() => import('./pages/validation_lab/LabFixtureStudioPage'));
const LabBenchmarksTwinPage = lazy(() => import('./pages/validation_lab/LabBenchmarksTwinPage'));
const LabReconDatasetPage = lazy(() => import('./pages/validation_lab/LabReconDatasetPage'));
const LabExperimentsPage = lazy(() => import('./pages/validation_lab/LabExperimentsPage'));
const LabAuditExportsPage = lazy(() => import('./pages/validation_lab/LabAuditExportsPage'));

export default function App() {
  const { settings } = useSettings();

  const [activePage, setActivePage] = useState('soc_overview');
  const [navContext, setNavContext] = useState({});
  const [backendOnline, setBackendOnline] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [monitorStatus, setMonitorStatus] = useState({ status: 'IDLE', total_packets_received: 0 });
  const [pendingApprovalsCount, setPendingApprovalsCount] = useState(0);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [incidentsSummary, setIncidentsSummary] = useState([]);
  const [hostsSummary, setHostsSummary] = useState([]);
  const [refreshSignal, setRefreshSignal] = useState(0);

  const [paletteOpen, setPaletteOpen] = useState(false);
  const [paletteInitialQuery, setPaletteInitialQuery] = useState('');
  const [notifDrawerOpen, setNotifDrawerOpen] = useState(false);

  const syncAbortRef = useRef(null);
  const syncInFlightRef = useRef(false);
  const syncGlobalState = useCallback(async () => {
    // DEF-05 fix: dedup overlapping polls, cancel cleanly on unmount, ignore expected AbortError
    if (syncInFlightRef.current) return;
    syncInFlightRef.current = true;
    const ctrl = new AbortController();
    syncAbortRef.current = ctrl;
    try {
      const opts = { signal: ctrl.signal };
      const [monRes, appRes, notifRes, incRes, hostRes] = await Promise.all([
        apiFetch('/api/v1/monitor/status', opts),
        apiFetch('/api/v1/approvals/pending', opts),
        apiFetch('/api/v1/dashboard/notifications', opts),
        apiFetch('/api/v1/incidents?limit=30', opts),
        apiFetch('/api/v1/dashboard/hosts?compact=true', opts),
      ]);
      if (ctrl.signal.aborted) return;
      setMonitorStatus(monRes);
      setPendingApprovalsCount(Array.isArray(appRes) ? appRes.length : 0);
      setNotifications(notifRes.notifications || []);
      setUnreadCount(notifRes.unread_count || 0);
      setIncidentsSummary(Array.isArray(incRes) ? incRes : []);
      setHostsSummary(hostRes?.hosts || []);
      setBackendOnline(true);
    } catch (err) {
      if (err?.name === 'AbortError' || ctrl.signal.aborted) return;
      setBackendOnline(false);
    } finally {
      syncInFlightRef.current = false;
      if (syncAbortRef.current === ctrl) syncAbortRef.current = null;
    }
  }, []);

  useEffect(() => {
    syncGlobalState();
    const pollSec = settings.autoRefreshSeconds || 5;
    if (pollSec <= 0) return () => { syncAbortRef.current?.abort(); };
    const id = setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) return;
      syncGlobalState();
    }, pollSec * 1000);
    return () => {
      clearInterval(id);
      syncAbortRef.current?.abort();
    };
  }, [syncGlobalState, settings.autoRefreshSeconds]);

  // Real-time WebSocket connectivity with debounced refresh, duplicate suppression & WS ticket auth
  const wsSyncTimerRef = useRef(null);
  const seenWsEventIdsRef = useRef(new Set());
  useEffect(() => {
    let ws = null;
    let reconnectTimer = null;
    let unmounted = false;
    let connecting = false;

    const scheduleRefresh = () => {
      if (wsSyncTimerRef.current) return;
      wsSyncTimerRef.current = setTimeout(() => {
        wsSyncTimerRef.current = null;
        if (!unmounted) {
          setRefreshSignal((n) => n + 1);
          syncGlobalState();
        }
      }, 600);
    };

    const connect = async (prefetchedTicket = null) => {
      if (unmounted || connecting) return;
      connecting = true;
      try {
        if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
          return;
        }
        let wsUrl = `${WS_BASE}/api/v1/monitor/ws`;
        let requiresTicket = false;
        let ticket = typeof prefetchedTicket === 'string' && prefetchedTicket ? prefetchedTicket : null;
        try {
          const healthRes = await fetch(`${API_BASE}/health`);
          if (healthRes.ok) {
            const healthJson = await healthRes.json();
            requiresTicket = Boolean(healthJson?.global_mutation_token_env_set);
          }
        } catch {
          setWsConnected(false);
          if (!unmounted) {
            reconnectTimer = setTimeout(() => connect(), 3500);
          }
          return;
        }

        if (requiresTicket && !ticket) {
          let opToken = '';
          try {
            opToken = typeof window !== 'undefined' ? window.sessionStorage.getItem('trinetra_operator_token') || '' : '';
          } catch {
            opToken = '';
          }
          if (!opToken) {
            setWsConnected(false);
            return;
          }
          try {
            const verifyRes = await fetch(`${API_BASE}/api/v1/auth/operator-verify`, {
              method: 'POST',
              headers: { 'X-TRINETRA-Token': opToken },
            });
            if (!verifyRes.ok) {
              setWsConnected(false);
              if (verifyRes.status === 401 && typeof window !== 'undefined') {
                window.dispatchEvent(new CustomEvent('trinetra:auth-required'));
              }
              return;
            }
            const verifyJson = await verifyRes.json().catch(() => ({}));
            ticket = verifyJson?.ws_ticket || '';
          } catch {
            setWsConnected(false);
            if (!unmounted) {
              reconnectTimer = setTimeout(() => connect(), 3500);
            }
            return;
          }
        }

        if (ticket) {
          wsUrl = `${WS_BASE}/api/v1/monitor/ws?ticket=${encodeURIComponent(ticket)}`;
        }
        if (unmounted) return;

        ws = new WebSocket(wsUrl);
        ws.onopen = () => {
          setWsConnected(true);
        };
        ws.onmessage = (event) => {
          try {
            const msg = JSON.parse(event.data);
            if (msg.event_type === 'WS_HEARTBEAT') {
              return;
            }
            if (msg.event_id) {
              if (seenWsEventIdsRef.current.has(msg.event_id)) return;
              if (seenWsEventIdsRef.current.size > 256) seenWsEventIdsRef.current.clear();
              seenWsEventIdsRef.current.add(msg.event_id);
            }
            if (
              [
                'MONITORING_STARTED',
                'MONITORING_STOPPED',
                'MONITORING_PAUSED',
                'MONITORING_RESUMED',
                'PREDICTION_GENERATED',
                'TRIGGER_DECISION',
                'RISK_LEVEL_CHANGED',
                'ATTACK_STAGE_CHANGED',
                'CAPTURE_HEALTH',
                'ERROR_ALERT',
                'INCIDENT_CREATED',
                'INCIDENT_STATUS_CHANGED',
                'APPROVAL_REQUESTED',
                'APPROVAL_COMPLETED',
                'SIMULATION_COMPLETED',
                'VERIFICATION_COMPLETED',
                'ROLLBACK_COMPLETED',
              ].includes(msg.event_type)
            ) {
              scheduleRefresh();
            }
          } catch {
            // ignore malformed frame
          }
        };
        ws.onerror = () => setWsConnected(false);
        ws.onclose = () => {
          setWsConnected(false);
          ws = null;
          if (!unmounted) {
            reconnectTimer = setTimeout(() => connect(), 3500);
          }
        };
      } catch {
        setWsConnected(false);
      } finally {
        connecting = false;
      }
    };

    const onAuthUnlocked = (ev) => {
      if (reconnectTimer) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
      connect(ev?.detail?.wsTicket || null);
    };
    window.addEventListener('trinetra:auth-unlocked', onAuthUnlocked);
    connect();
    return () => {
      unmounted = true;
      window.removeEventListener('trinetra:auth-unlocked', onAuthUnlocked);
      if (ws) ws.close();
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (wsSyncTimerRef.current) clearTimeout(wsSyncTimerRef.current);
    };
  }, [syncGlobalState]);

  // Global Ctrl+K / Cmd+K shortcut
  useEffect(() => {
    const onKeyDown = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setPaletteInitialQuery('');
        setPaletteOpen((open) => !open);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const handleNavigate = useCallback((pageId, context = {}) => {
    setActivePage(pageId);
    setNavContext(context || {});
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  const handleMarkNotifRead = async (notifId) => {
    try {
      await apiFetch(`/api/v1/dashboard/notifications/${encodeURIComponent(notifId)}/read`, {
        method: 'POST',
      });
      await syncGlobalState();
    } catch {
      // ignore
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await apiFetch('/api/v1/dashboard/notifications/read-all', { method: 'POST' });
      await syncGlobalState();
    } catch {
      // ignore
    }
  };

  const breadcrumbs = [];
  if (activePage === 'host_intelligence' && navContext?.hostIp) {
    breadcrumbs.push(navContext.hostIp);
  }
  if (activePage === 'incident_management' && navContext?.incidentId) {
    breadcrumbs.push(navContext.incidentId);
  }
  if (activePage === 'threat_intelligence' && navContext?.targetIp) {
    breadcrumbs.push(navContext.targetIp);
  }

  const renderPage = () => {
    switch (activePage) {
      case 'soc_overview':
        return <SocOverviewPage onNavigate={handleNavigate} refreshSignal={refreshSignal} />;
      case 'network_monitoring':
        return <NetworkMonitoringPage onNavigate={handleNavigate} refreshSignal={refreshSignal} />;
      case 'network_topology':
        return <NetworkTopologyPage onNavigate={handleNavigate} refreshSignal={refreshSignal} />;
      case 'traffic_replay':
        return <TrafficReplayStudioPage onStatusSync={syncGlobalState} refreshSignal={refreshSignal} />;
      case 'world_model':
        return <WorldModelPage onNavigate={handleNavigate} refreshSignal={refreshSignal} />;
      case 'threat_intelligence':
        return (
          <ThreatIntelligencePage
            initialTargetIp={navContext?.targetIp}
            onNavigate={handleNavigate}
            refreshSignal={refreshSignal}
          />
        );
      case 'host_intelligence':
        return (
          <HostIntelligencePage
            initialHostIp={navContext?.hostIp}
            onNavigate={handleNavigate}
            refreshSignal={refreshSignal}
          />
        );
      case 'incident_management':
        return (
          <IncidentManagementPage
            initialIncidentId={navContext?.incidentId}
            onNavigate={handleNavigate}
            refreshSignal={refreshSignal}
          />
        );
      case 'agent_command_centre':
        return <AgentCommandCentrePage onNavigate={handleNavigate} refreshSignal={refreshSignal} />;
      case 'guardian_safety':
        return <GuardianSafetyPage onNavigate={handleNavigate} refreshSignal={refreshSignal} />;
      case 'human_approvals':
        return (
          <HumanApprovalsPage
            onNavigate={handleNavigate}
            refreshSignal={refreshSignal}
            onApprovalChanged={syncGlobalState}
          />
        );
      case 'response_verification':
        return <ResponseVerificationPage onNavigate={handleNavigate} refreshSignal={refreshSignal} />;
      case 'analytics_research':
        return <AnalyticsResearchPage refreshSignal={refreshSignal} />;
      case 'security_events':
        return <SecurityEventExplorerPage onNavigate={handleNavigate} refreshSignal={refreshSignal} />;
      case 'reports_audit':
        return <ReportsAuditPage refreshSignal={refreshSignal} />;
      case 'notifications':
        return (
          <NotificationsPage
            notifications={notifications}
            onMarkRead={handleMarkNotifRead}
            onMarkAllRead={handleMarkAllRead}
            onRefresh={syncGlobalState}
            onNavigate={handleNavigate}
          />
        );
      case 'system_health':
        return (
          <SystemHealthPage
            backendOnline={backendOnline}
            wsConnected={wsConnected}
            refreshSignal={refreshSignal}
          />
        );
      case 'settings':
        return <SettingsPage />;
      case 'endpoint_overview':
        return <EndpointOverviewPage refreshSignal={refreshSignal} />;
      case 'device_inventory':
        return <DeviceInventoryPage refreshSignal={refreshSignal} />;
      case 'process_monitoring':
        return <ProcessMonitoringPage refreshSignal={refreshSignal} />;
      case 'service_health':
        return <ServiceHealthPage refreshSignal={refreshSignal} />;
      case 'file_integrity':
        return <FileIntegrityPage refreshSignal={refreshSignal} />;
      case 'security_posture':
        return <SecurityPosturePage refreshSignal={refreshSignal} />;
      case 'endpoint_events':
        return <EndpointEventExplorerPage refreshSignal={refreshSignal} />;
      case 'malware_overview':
        return <MalwareProtectionPage refreshSignal={refreshSignal} />;
      case 'malware_investigation':
        return <MalwareInvestigationPage refreshSignal={refreshSignal} />;
      case 'quarantine_centre':
        return <QuarantineCentrePage refreshSignal={refreshSignal} />;
      case 'scan_history':
        return <ScanHistoryPage refreshSignal={refreshSignal} />;
      case 'firewall_overview':
        return <FirewallOverviewPage refreshSignal={refreshSignal} />;
      case 'firewall_rules':
        return <FirewallRulesPage refreshSignal={refreshSignal} />;
      case 'connection_intel':
        return <ConnectionIntelligencePage refreshSignal={refreshSignal} />;
      case 'defensive_blocking':
        return <DefensiveBlockingPage refreshSignal={refreshSignal} />;
      case 'network_healing':
        return <NetworkHealingPage refreshSignal={refreshSignal} />;
      case 'firewall_audit':
        return <FirewallAuditPage refreshSignal={refreshSignal} />;
      case 'code_security_overview':
        return <CodeSecurityOverviewPage refreshSignal={refreshSignal} />;
      case 'repository_management':
        return <RepositoryManagementPage refreshSignal={refreshSignal} />;
      case 'vulnerability_explorer':
        return <VulnerabilityExplorerPage refreshSignal={refreshSignal} />;
      case 'dependency_security':
        return <DependencySecurityPage refreshSignal={refreshSignal} />;
      case 'secret_detection':
        return <SecretDetectionPage refreshSignal={refreshSignal} />;
      case 'ai_code_healing':
        return <AiCodeHealingPage refreshSignal={refreshSignal} />;
      case 'patch_review':
        return <PatchReviewPage refreshSignal={refreshSignal} />;
      case 'code_security_audit':
        return <CodeSecurityAuditPage refreshSignal={refreshSignal} />;
      case 'os_health_diagnostics':
        return <OsHealthDiagnosticsPage refreshSignal={refreshSignal} />;
      case 'application_recovery':
        return <ApplicationRecoveryPage refreshSignal={refreshSignal} />;
      case 'service_recovery':
        return <ServiceRecoveryPage refreshSignal={refreshSignal} />;
      case 'system_integrity_config':
        return <SystemIntegrityConfigPage refreshSignal={refreshSignal} />;
      case 'system_healing_centre':
        return <SystemHealingCentrePage refreshSignal={refreshSignal} />;
      case 'recovery_history_audit':
        return <RecoveryHistoryAuditPage refreshSignal={refreshSignal} />;
      case 'managed_endpoints':
        return <ManagedEndpointsPage refreshSignal={refreshSignal} />;
      case 'device_trust_containment':
        return <DeviceTrustContainmentPage refreshSignal={refreshSignal} />;
      case 'endpoint_isolation_centre':
        return <EndpointIsolationCentrePage refreshSignal={refreshSignal} />;
      case 'recovery_reintegration':
        return <RecoveryReintegrationPage refreshSignal={refreshSignal} />;
      case 'containment_history_audit':
        return <ContainmentHistoryAuditPage refreshSignal={refreshSignal} />;
      case 'backup_overview':
        return <BackupOverviewPage refreshSignal={refreshSignal} />;
      case 'backup_management':
        return <BackupManagementPage refreshSignal={refreshSignal} />;
      case 'ransomware_intelligence':
        return <RansomwareIntelligencePage refreshSignal={refreshSignal} />;
      case 'recovery_point_explorer':
        return <RecoveryPointExplorerPage refreshSignal={refreshSignal} />;
      case 'automated_data_recovery':
        return <AutomatedDataRecoveryPage refreshSignal={refreshSignal} />;
      case 'disaster_recovery_audit':
        return <DisasterRecoveryAuditPage refreshSignal={refreshSignal} />;
      case 'cyber_digital_twin':
        return <CyberDigitalTwinPage refreshSignal={refreshSignal} />;
      case 'action_world_model':
        return <ActionWorldModelPage refreshSignal={refreshSignal} />;
      case 'defensive_action_simulator':
        return <DefensiveActionSimulatorPage refreshSignal={refreshSignal} />;
      case 'counterfactual_intelligence':
        return <CounterfactualIntelligencePage refreshSignal={refreshSignal} />;
      case 'predictive_recovery_planning':
        return <PredictiveRecoveryPlanningPage refreshSignal={refreshSignal} />;
      case 'world_model_research_lab':
        return <WorldModelResearchLabPage refreshSignal={refreshSignal} />;
      case 'action_experience_explorer':
        return <ActionExperienceExplorerPage refreshSignal={refreshSignal} />;
      case 'autonomous_defence_command':
        return <AutonomousDefenceCommandPage refreshSignal={refreshSignal} />;
      case 'multi_agent_orchestration':
        return <MultiAgentOrchestrationPage refreshSignal={refreshSignal} />;
      case 'cross_domain_incident_intel':
        return <CrossDomainIncidentIntelPage refreshSignal={refreshSignal} />;
      case 'unified_response_planning':
        return <UnifiedResponsePlanningPage refreshSignal={refreshSignal} />;
      case 'predictive_action_assessment':
        return <PredictiveActionAssessmentPage refreshSignal={refreshSignal} />;
      case 'autonomy_governance_centre':
        return <AutonomyGovernanceCentrePage refreshSignal={refreshSignal} />;
      case 'controlled_exec_verification':
        return <ControlledExecVerificationPage refreshSignal={refreshSignal} />;
      case 'reflective_learning_analytics':
        return <ReflectiveLearningAnalyticsPage refreshSignal={refreshSignal} />;
      case 'platform_overview':
        return <PlatformOverviewPage refreshSignal={refreshSignal} />;
      case 'dataset_registry':
        return <DatasetRegistryPage refreshSignal={refreshSignal} />;
      case 'dataset_integrity':
        return <DatasetIntegrityPage refreshSignal={refreshSignal} />;
      case 'resource_monitor':
        return <ResourceMonitorPage refreshSignal={refreshSignal} />;
      case 'system_capabilities':
        return <SystemCapabilitiesPage refreshSignal={refreshSignal} />;
      case 'configuration_readiness':
        return <ConfigurationReadinessPage refreshSignal={refreshSignal} />;
      case 'database_overview':
        return <DatabaseOverviewPage refreshSignal={refreshSignal} />;
      case 'database_schema_explorer':
        return <DatabaseSchemaExplorerPage refreshSignal={refreshSignal} />;
      case 'database_health_connections':
        return <DatabaseHealthConnectionsPage refreshSignal={refreshSignal} />;
      case 'data_integrity_migration':
        return <DataIntegrityMigrationPage refreshSignal={refreshSignal} />;
      case 'analytical_storage':
        return <AnalyticalStoragePage refreshSignal={refreshSignal} />;
      case 'database_backup_recovery':
        return <DatabaseBackupRecoveryPage refreshSignal={refreshSignal} />;
      case 'de_overview':
        return <DataEngineeringOverviewPage refreshSignal={refreshSignal} />;
      case 'de_processing_centre':
        return <DatasetProcessingCentrePage refreshSignal={refreshSignal} />;
      case 'de_schema_explorer':
        return <DeSchemaExplorerPage refreshSignal={refreshSignal} />;
      case 'de_quality_dashboard':
        return <DataQualityDashboardPage refreshSignal={refreshSignal} />;
      case 'de_parquet_explorer':
        return <ParquetStorageExplorerPage refreshSignal={refreshSignal} />;
      case 'de_feature_workspace':
        return <FeatureEngineeringWorkspacePage refreshSignal={refreshSignal} />;
      case 'de_analytics_explorer':
        return <AnalyticalQueryExplorerPage refreshSignal={refreshSignal} />;
      case 'de_provenance_history':
        return <ProcessingHistoryProvenancePage refreshSignal={refreshSignal} />;
      case 'de_worker_monitor':
        return <ProcessingWorkerMonitorPage refreshSignal={refreshSignal} />;
      case 'de_semantic_knowledge':
        return <SecurityKnowledgeNormalizationPage refreshSignal={refreshSignal} />;
      case 'de_relationship_explorer':
        return <DataRelationshipExplorerPage refreshSignal={refreshSignal} />;
      case 'de_lineage_integrity':
        return <DatasetLineageIntegrityPage refreshSignal={refreshSignal} />;
      case 'vi_overview':
        return <ViOverviewPage refreshSignal={refreshSignal} />;
      case 'vi_knowledge_base':
        return <ViKnowledgeBasePage refreshSignal={refreshSignal} />;
      case 'vi_cve_investigation':
        return <ViCveInvestigationPage refreshSignal={refreshSignal} />;
      case 'vi_cvss_intelligence':
        return <ViCvssIntelligencePage refreshSignal={refreshSignal} />;
      case 'vi_epss_intelligence':
        return <ViEpssIntelligencePage refreshSignal={refreshSignal} />;
      case 'vi_kev':
        return <ViKevPage refreshSignal={refreshSignal} />;
      case 'vi_dependency_intel':
        return <ViDependencyIntelPage refreshSignal={refreshSignal} />;
      case 'vi_sbom_inventory':
        return <ViSbomInventoryPage refreshSignal={refreshSignal} />;
      case 'vi_weakness_intel':
        return <ViWeaknessIntelPage refreshSignal={refreshSignal} />;
      case 'vi_applicability_vex':
        return <ViApplicabilityVexPage refreshSignal={refreshSignal} />;
      case 'vi_risk_prioritization':
        return <ViRiskPrioritizationPage refreshSignal={refreshSignal} />;
      case 'vi_remediation_centre':
        return <ViRemediationCentrePage refreshSignal={refreshSignal} />;
      case 'ti_overview':
        return <TiOverviewPage refreshSignal={refreshSignal} />;
      case 'ti_knowledge_graph':
        return <TiKnowledgeGraphPage refreshSignal={refreshSignal} />;
      case 'ti_mitre_attack':
        return <TiMitreAttackPage refreshSignal={refreshSignal} />;
      case 'ti_mitre_d3fend':
        return <TiMitreD3fendPage refreshSignal={refreshSignal} />;
      case 'ti_indicators':
        return <TiIndicatorIntelPage refreshSignal={refreshSignal} />;
      case 'ti_malware_meta':
        return <TiMalwareMetadataPage refreshSignal={refreshSignal} />;
      case 'ti_weakness_patterns':
        return <TiWeaknessPatternsPage refreshSignal={refreshSignal} />;
      case 'ti_evidence_correlation':
        return <TiEvidenceCorrelationPage refreshSignal={refreshSignal} />;
      case 'ti_defensive_coverage':
        return <TiDefensiveCoveragePage refreshSignal={refreshSignal} />;
      case 'ti_timeline':
        return <TiTimelinePage refreshSignal={refreshSignal} />;
      case 'ti_sources_freshness':
        return <TiSourcesFreshnessPage refreshSignal={refreshSignal} />;
      case 'ti_provenance_audit':
        return <TiProvenanceAuditPage refreshSignal={refreshSignal} />;
      case 'det_overview':
        return <DeOverviewPage refreshSignal={refreshSignal} />;
      case 'det_sources':
        return <DeSourcesPage refreshSignal={refreshSignal} />;
      case 'det_rule_catalog':
        return <DeRuleCatalogPage refreshSignal={refreshSignal} />;
      case 'det_rule_detail':
        return <DeRuleDetailPage refreshSignal={refreshSignal} />;
      case 'det_sigma_workbench':
        return <DeSigmaWorkbenchPage refreshSignal={refreshSignal} />;
      case 'det_elastic_workbench':
        return <DeElasticWorkbenchPage refreshSignal={refreshSignal} />;
      case 'det_yara_workbench':
        return <DeYaraWorkbenchPage refreshSignal={refreshSignal} />;
      case 'det_replay_studio':
        return <DeReplayStudioPage refreshSignal={refreshSignal} />;
      case 'det_alerts':
        return <DeAlertsPage refreshSignal={refreshSignal} />;
      case 'det_alert_detail':
        return <DeAlertDetailPage refreshSignal={refreshSignal} />;
      case 'det_attack_coverage':
        return <DeAttackCoveragePage refreshSignal={refreshSignal} />;
      case 'det_coverage_gaps':
        return <DeCoverageGapsPage refreshSignal={refreshSignal} />;
      case 'det_tuning_suppressions':
        return <DeTuningSuppressionsPage refreshSignal={refreshSignal} />;
      case 'det_cyberheal_bridge':
        return <DeCyberHealBridgePage refreshSignal={refreshSignal} />;
      case 'epi_command_centre':
        return <EpiCommandCentrePage refreshSignal={refreshSignal} />;
      case 'epi_device_inventory':
        return <EpiDeviceInventoryPage refreshSignal={refreshSignal} />;
      case 'epi_resource_monitor':
        return <EpiResourceMonitorPage refreshSignal={refreshSignal} />;
      case 'epi_process_intel':
        return <EpiProcessIntelPage refreshSignal={refreshSignal} />;
      case 'epi_service_intel':
        return <EpiServiceIntelPage refreshSignal={refreshSignal} />;
      case 'epi_app_health':
        return <EpiAppHealthPage refreshSignal={refreshSignal} />;
      case 'epi_windows_events':
        return <EpiWindowsEventsPage refreshSignal={refreshSignal} />;
      case 'epi_linux_events':
        return <EpiLinuxEventsPage refreshSignal={refreshSignal} />;
      case 'epi_file_integrity':
        return <EpiFileIntegrityPage refreshSignal={refreshSignal} />;
      case 'epi_software_inventory':
        return <EpiSoftwareInventoryPage refreshSignal={refreshSignal} />;
      case 'epi_security_posture':
        return <EpiSecurityPosturePage refreshSignal={refreshSignal} />;
      case 'epi_behaviour_anomaly':
        return <EpiBehaviourAnomalyPage refreshSignal={refreshSignal} />;
      case 'epi_timeline':
        return <EpiTimelinePage refreshSignal={refreshSignal} />;
      case 'epi_telemetry_governance':
        return <EpiTelemetryGovernancePage refreshSignal={refreshSignal} />;
      case 'neti_command_centre':
        return <NetiCommandCentrePage refreshSignal={refreshSignal} />;
      case 'neti_sources':
        return <NetiSourceRegistryPage refreshSignal={refreshSignal} />;
      case 'neti_authorizations':
        return <NetiAuthorizationsPage refreshSignal={refreshSignal} />;
      case 'neti_flow_windows':
        return <NetiFlowWindowsPage refreshSignal={refreshSignal} />;
      case 'neti_devices':
        return <NetiDeviceInventoryPage refreshSignal={refreshSignal} />;
      case 'neti_topology':
        return <NetiTopologyPage refreshSignal={refreshSignal} />;
      case 'neti_dns':
        return <NetiDnsIntelligencePage refreshSignal={refreshSignal} />;
      case 'neti_health':
        return <NetiHealthPage refreshSignal={refreshSignal} />;
      case 'neti_baselines':
        return <NetiBaselinesPage refreshSignal={refreshSignal} />;
      case 'neti_anomalies':
        return <NetiAnomaliesPage refreshSignal={refreshSignal} />;
      case 'neti_risks':
        return <NetiRisksPage refreshSignal={refreshSignal} />;
      case 'neti_correlations':
        return <NetiCorrelationsPage refreshSignal={refreshSignal} />;
      case 'neti_digital_twin':
        return <NetiDigitalTwinPage refreshSignal={refreshSignal} />;
      case 'neti_replays':
        return <NetiReplayStudioPage refreshSignal={refreshSignal} />;
      case 'neti_compatibility':
        return <NetiCompatibilityPage refreshSignal={refreshSignal} />;
      case 'neti_cyberheal':
        return <NetiCyberHealPage refreshSignal={refreshSignal} />;
      case 'neti_viewer':
        return <NetiUniversalViewerPage refreshSignal={refreshSignal} />;
      case 'neti_privacy_audit':
        return <NetiPrivacyAuditPage refreshSignal={refreshSignal} />;
      case 'idi_command_centre':
        return <IdiCommandCentrePage refreshSignal={refreshSignal} />;
      case 'idi_sources':
        return <IdiSourceRegistryPage refreshSignal={refreshSignal} />;
      case 'idi_inventory':
        return <IdiInventoryPage refreshSignal={refreshSignal} />;
      case 'idi_profile_evidence':
        return <IdiProfileEvidencePage refreshSignal={refreshSignal} />;
      case 'idi_auth_activity':
        return <IdiAuthActivityPage refreshSignal={refreshSignal} />;
      case 'idi_auth_history':
        return <IdiAuthHistoryPage refreshSignal={refreshSignal} />;
      case 'idi_sessions':
        return <IdiSessionIntelPage refreshSignal={refreshSignal} />;
      case 'idi_ueba':
        return <IdiUebaPage refreshSignal={refreshSignal} />;
      case 'idi_anomalies':
        return <IdiAnomaliesPage refreshSignal={refreshSignal} />;
      case 'idi_account_health':
        return <IdiAccountHealthPage refreshSignal={refreshSignal} />;
      case 'idi_priv_governance':
        return <IdiPrivGovernancePage refreshSignal={refreshSignal} />;
      case 'idi_access_review':
        return <IdiAccessReviewPage refreshSignal={refreshSignal} />;
      case 'idi_mfa_posture':
        return <IdiMfaPosturePage refreshSignal={refreshSignal} />;
      case 'idi_risks':
        return <IdiRiskAssessmentPage refreshSignal={refreshSignal} />;
      case 'idi_graph':
        return <IdiRelationshipGraphPage refreshSignal={refreshSignal} />;
      case 'idi_timeline':
        return <IdiTimelinePage refreshSignal={refreshSignal} />;
      case 'idi_endpoint_corr':
        return <IdiEndpointCorrPage refreshSignal={refreshSignal} />;
      case 'idi_network_corr':
        return <IdiNetworkCorrPage refreshSignal={refreshSignal} />;
      case 'idi_detection_cov':
        return <IdiDetectionCovPage refreshSignal={refreshSignal} />;
      case 'idi_digital_twin':
        return <IdiDigitalTwinPage refreshSignal={refreshSignal} />;
      case 'idi_replay_studio':
        return <IdiReplayStudioPage refreshSignal={refreshSignal} />;
      case 'idi_cyberheal':
        return <IdiCyberHealAdvisoryPage refreshSignal={refreshSignal} />;
      case 'idi_privacy_gov':
        return <IdiPrivacyGovernancePage refreshSignal={refreshSignal} />;
      case 'idi_audit_reports':
        return <IdiAuditReportsPage refreshSignal={refreshSignal} />;
      case 'aii_command_centre':
        return <AiiCommandCentrePage refreshSignal={refreshSignal} />;
      case 'aii_hardware':
        return <AiiHardwarePage refreshSignal={refreshSignal} />;
      case 'aii_datasets':
        return <AiiDatasetsPage refreshSignal={refreshSignal} />;
      case 'aii_features':
        return <AiiFeaturesPage refreshSignal={refreshSignal} />;
      case 'aii_leakage':
        return <AiiLeakageAuditPage refreshSignal={refreshSignal} />;
      case 'aii_splits':
        return <AiiSplitsPage refreshSignal={refreshSignal} />;
      case 'aii_stat_baselines':
        return <AiiStatBaselinesPage refreshSignal={refreshSignal} />;
      case 'aii_classical_lab':
        return <AiiClassicalLabPage refreshSignal={refreshSignal} />;
      case 'aii_deep_lab':
        return <AiiDeepLearningLabPage refreshSignal={refreshSignal} />;
      case 'aii_temporal_lab':
        return <AiiTemporalLabPage refreshSignal={refreshSignal} />;
      case 'aii_training_jobs':
        return <AiiTrainingJobsPage refreshSignal={refreshSignal} />;
      case 'aii_loss_curves':
        return <AiiLossCurvesPage refreshSignal={refreshSignal} />;
      case 'aii_model_registry':
        return <AiiModelRegistryPage refreshSignal={refreshSignal} />;
      case 'aii_arch_explorer':
        return <AiiArchExplorerPage refreshSignal={refreshSignal} />;
      case 'aii_comparison':
        return <AiiComparisonPage refreshSignal={refreshSignal} />;
      case 'aii_eval_dashboard':
        return <AiiEvalDashboardPage refreshSignal={refreshSignal} />;
      case 'aii_confusion':
        return <AiiConfusionMatrixPage refreshSignal={refreshSignal} />;
      case 'aii_pr_analytics':
        return <AiiPrecisionRecallPage refreshSignal={refreshSignal} />;
      case 'aii_calibration':
        return <AiiCalibrationPage refreshSignal={refreshSignal} />;
      case 'aii_explainability':
        return <AiiExplainabilityPage refreshSignal={refreshSignal} />;
      case 'aii_uncertainty':
        return <AiiUncertaintyPage refreshSignal={refreshSignal} />;
      case 'aii_drift':
        return <AiiDriftMonitorPage refreshSignal={refreshSignal} />;
      case 'aii_ensemble':
        return <AiiEnsemblePage refreshSignal={refreshSignal} />;
      case 'aii_network_anom':
        return <AiiNetworkAnomalyPage refreshSignal={refreshSignal} />;
      case 'aii_endpoint_anom':
        return <AiiEndpointAnomalyPage refreshSignal={refreshSignal} />;
      case 'aii_identity_anom':
        return <AiiIdentityAnomalyPage refreshSignal={refreshSignal} />;
      case 'aii_shadow':
        return <AiiShadowMonitorPage refreshSignal={refreshSignal} />;
      case 'aii_cyberheal':
        return <AiiCyberHealAdvisoryPage refreshSignal={refreshSignal} />;
      case 'aii_governance':
        return <AiiGovernanceSafetyPage refreshSignal={refreshSignal} />;
      case 'aii_reports_audit':
        return <AiiReportsAuditPage refreshSignal={refreshSignal} />;
      case 'inci_command_centre':
        return <InciCommandCentrePage refreshSignal={refreshSignal} />;
      case 'inci_soc_overview':
        return <InciSocOverviewPage refreshSignal={refreshSignal} />;
      case 'inci_evidence_explorer':
        return <InciEvidenceExplorerPage refreshSignal={refreshSignal} />;
      case 'inci_source_health':
        return <InciSourceHealthPage refreshSignal={refreshSignal} />;
      case 'inci_alert_correlation':
        return <InciAlertCorrelationPage refreshSignal={refreshSignal} />;
      case 'inci_incident_queue':
        return <InciIncidentQueuePage refreshSignal={refreshSignal} />;
      case 'inci_investigation':
        return <InciInvestigationPage refreshSignal={refreshSignal} />;
      case 'inci_details_evidence':
        return <InciDetailsEvidencePage refreshSignal={refreshSignal} />;
      case 'inci_timeline':
        return <InciTimelinePage refreshSignal={refreshSignal} />;
      case 'inci_rel_graph':
        return <InciRelGraphPage refreshSignal={refreshSignal} />;
      case 'inci_affected_assets':
        return <InciAffectedAssetsPage refreshSignal={refreshSignal} />;
      case 'inci_identity_impact':
        return <InciIdentityImpactPage refreshSignal={refreshSignal} />;
      case 'inci_network_impact':
        return <InciNetworkImpactPage refreshSignal={refreshSignal} />;
      case 'inci_endpoint_impact':
        return <InciEndpointImpactPage refreshSignal={refreshSignal} />;
      case 'inci_root_cause':
        return <InciRootCausePage refreshSignal={refreshSignal} />;
      case 'inci_risk_severity':
        return <InciRiskSeverityPage refreshSignal={refreshSignal} />;
      case 'inci_evidence_confidence':
        return <InciEvidenceConfidencePage refreshSignal={refreshSignal} />;
      case 'inci_cross_domain':
        return <InciCrossDomainPage refreshSignal={refreshSignal} />;
      case 'inci_ai_investigation':
        return <InciAiInvestigationPage refreshSignal={refreshSignal} />;
      case 'inci_cyberheal_workflow':
        return <InciCyberHealWorkflowPage refreshSignal={refreshSignal} />;
      case 'inci_guardian_review':
        return <InciGuardianReviewPage refreshSignal={refreshSignal} />;
      case 'inci_response_planning':
        return <InciResponsePlanningPage refreshSignal={refreshSignal} />;
      case 'inci_human_review':
        return <InciHumanReviewPage refreshSignal={refreshSignal} />;
      case 'inci_digital_twin':
        return <InciDigitalTwinPage refreshSignal={refreshSignal} />;
      case 'inci_replay_studio':
        return <InciReplayStudioPage refreshSignal={refreshSignal} />;
      case 'inci_verification':
        return <InciVerificationPage refreshSignal={refreshSignal} />;
      case 'inci_reflective_learning':
        return <InciReflectiveLearningPage refreshSignal={refreshSignal} />;
      case 'inci_reports_audit':
        return <InciReportsAuditPage refreshSignal={refreshSignal} />;
      case 'pwm_overview':
        return <PwmOverviewPage refreshSignal={refreshSignal} />;
      case 'pwm_state_explorer':
        return <PwmStateExplorerPage refreshSignal={refreshSignal} />;
      case 'pwm_feature_inspector':
        return <PwmFeatureInspectorPage refreshSignal={refreshSignal} />;
      case 'pwm_dataset_quality':
        return <PwmDatasetQualityPage refreshSignal={refreshSignal} />;
      case 'pwm_sequence_studio':
        return <PwmSequenceStudioPage refreshSignal={refreshSignal} />;
      case 'pwm_splits':
        return <PwmSplitsPage refreshSignal={refreshSignal} />;
      case 'pwm_leakage_audit':
        return <PwmLeakageAuditPage refreshSignal={refreshSignal} />;
      case 'pwm_stat_baselines':
        return <PwmStatBaselinesPage refreshSignal={refreshSignal} />;
      case 'pwm_ridge_research':
        return <PwmRidgeResearchPage refreshSignal={refreshSignal} />;
      case 'pwm_multi_horizon':
        return <PwmMultiHorizonPage refreshSignal={refreshSignal} />;
      case 'pwm_external_gen':
        return <PwmExternalGenPage refreshSignal={refreshSignal} />;
      case 'pwm_neural_readiness':
        return <PwmNeuralReadinessPage refreshSignal={refreshSignal} />;
      case 'pwm_early_warning':
        return <PwmEarlyWarningPage refreshSignal={refreshSignal} />;
      case 'pwm_uncertainty':
        return <PwmUncertaintyPage refreshSignal={refreshSignal} />;
      case 'pwm_attribution':
        return <PwmAttributionPage refreshSignal={refreshSignal} />;
      case 'pwm_digital_twin':
        return <PwmDigitalTwinPage refreshSignal={refreshSignal} />;
      case 'acwm_overview':
        return <AcwmOverviewPage refreshSignal={refreshSignal} />;
      case 'acwm_registries':
        return <AcwmRegistryDatasetsPage refreshSignal={refreshSignal} />;
      case 'acwm_leaderboard':
        return <AcwmModelLeaderboardPage refreshSignal={refreshSignal} />;
      case 'acwm_counterfactuals':
        return <AcwmCounterfactualPage refreshSignal={refreshSignal} />;
      case 'acwm_decision_twin':
        return <AcwmDecisionTwinPage refreshSignal={refreshSignal} />;
      case 'acwm_experiments':
        return <AcwmExperimentsAuditPage refreshSignal={refreshSignal} />;
      case 'cho_overview':
        return <ChoOverviewPage refreshSignal={refreshSignal} />;
      case 'cho_agents':
        return <ChoAgentsPage refreshSignal={refreshSignal} />;
      case 'cho_workflows':
        return <ChoWorkflowsPage refreshSignal={refreshSignal} />;
      case 'cho_messages':
        return <ChoMessagesPage refreshSignal={refreshSignal} />;
      case 'cho_learning':
        return <ChoLearningPage refreshSignal={refreshSignal} />;
      case 'cho_experiments':
        return <ChoExperimentsPage refreshSignal={refreshSignal} />;
      case 'upi_overview':
        return <UpiOverviewPage refreshSignal={refreshSignal} />;
      case 'upi_models':
        return <UpiModelRegistryPage refreshSignal={refreshSignal} />;
      case 'upi_decisions':
        return <UpiDecisionPacketsPage refreshSignal={refreshSignal} />;
      case 'upi_experiments':
        return <UpiExperimentsPage refreshSignal={refreshSignal} />;
      case 'ar_overview':
        return <ArOverviewPage refreshSignal={refreshSignal} />;
      case 'ar_apps_runtimes':
        return <ArAppsRuntimesPage refreshSignal={refreshSignal} />;
      case 'ar_scenarios':
        return <ArScenariosPage refreshSignal={refreshSignal} />;
      case 'ar_deps_predictive':
        return <ArDepsPredictivePage refreshSignal={refreshSignal} />;
      case 'ar_config_validator':
        return <ArConfigValidatorPage refreshSignal={refreshSignal} />;
      case 'ar_safety':
        return <ArSafetyGovernancePage refreshSignal={refreshSignal} />;
      case 'bdr_overview':
        return <BdrCommandCentrePage refreshSignal={refreshSignal} />;
      case 'bdr_sources_repos':
        return <BdrSourcesReposPage refreshSignal={refreshSignal} />;
      case 'bdr_backup_ops':
        return <BdrBackupOpsPage refreshSignal={refreshSignal} />;
      case 'bdr_restore':
        return <BdrRestoreLifecyclePage refreshSignal={refreshSignal} />;
      case 'bdr_retention':
        return <BdrRetentionCapacityPage refreshSignal={refreshSignal} />;
      case 'bdr_twin':
        return <BdrResilienceTwinPage refreshSignal={refreshSignal} />;
      case 'bdr_experiments':
        return <BdrExperimentsPage refreshSignal={refreshSignal} />;
      case 'bdr_audit':
        return <BdrAuditExportsPage refreshSignal={refreshSignal} />;
      case 'sci_overview':
        return <SciOverviewPage refreshSignal={refreshSignal} />;
      case 'sci_projects_deps':
        return <SciProjectsDepsPage refreshSignal={refreshSignal} />;
      case 'sci_advisories':
        return <SciAdvisoriesCatalogPage refreshSignal={refreshSignal} />;
      case 'sci_patch_studio':
        return <SciPatchStudioPage refreshSignal={refreshSignal} />;
      case 'sci_approvals':
        return <SciApprovalsLabPage refreshSignal={refreshSignal} />;
      case 'sci_experiments':
        return <SciExperimentsPage refreshSignal={refreshSignal} />;
      case 'sci_audit':
        return <SciAuditExportsPage refreshSignal={refreshSignal} />;
      case 'epr_overview':
        return <EprCommandCentrePage refreshSignal={refreshSignal} />;
      case 'epr_providers':
        return <EprProvidersPosturePage refreshSignal={refreshSignal} />;
      case 'epr_quarantine':
        return <EprContainmentQuarantinePage refreshSignal={refreshSignal} />;
      case 'epr_twin':
        return <EprDigitalTwinSimPage refreshSignal={refreshSignal} />;
      case 'epr_false_positive':
        return <EprFalsePositivePage refreshSignal={refreshSignal} />;
      case 'epr_experiments':
        return <EprExperimentsPage refreshSignal={refreshSignal} />;
      case 'epr_audit':
        return <EprAuditExportsPage refreshSignal={refreshSignal} />;
      case 'igv_overview':
        return <IgvCommandCentrePage refreshSignal={refreshSignal} />;
      case 'igv_providers':
        return <IgvProvidersImportPage refreshSignal={refreshSignal} />;
      case 'igv_lifecycle':
        return <IgvLifecycleMfaPage refreshSignal={refreshSignal} />;
      case 'igv_certifications':
        return <IgvCertificationsPage refreshSignal={refreshSignal} />;
      case 'igv_zero_trust':
        return <IgvZeroTrustPage refreshSignal={refreshSignal} />;
      case 'igv_experiments':
        return <IgvExperimentsPage refreshSignal={refreshSignal} />;
      case 'igv_audit':
        return <IgvAuditExportsPage refreshSignal={refreshSignal} />;
      case 'udt_overview':
        return <UdtCommandCentrePage refreshSignal={refreshSignal} />;
      case 'udt_topology_2d':
        return <UdtTopology2dPage refreshSignal={refreshSignal} />;
      case 'udt_topology_3d':
        return <UdtTopology3dPage refreshSignal={refreshSignal} />;
      case 'udt_snapshots_sim':
        return <UdtSnapshotsSimPage refreshSignal={refreshSignal} />;
      case 'udt_recovery_pred':
        return <UdtRecoveryPredPage refreshSignal={refreshSignal} />;
      case 'udt_experiments':
        return <UdtExperimentsPage refreshSignal={refreshSignal} />;
      case 'udt_audit':
        return <UdtAuditExportsPage refreshSignal={refreshSignal} />;
      case 'mlg_overview':
        return <MlgCommandCentrePage refreshSignal={refreshSignal} />;
      case 'mlg_registry':
        return <MlgRegistryPage refreshSignal={refreshSignal} />;
      case 'mlg_data_features':
        return <MlgDataFeaturesPage refreshSignal={refreshSignal} />;
      case 'mlg_drift_eval':
        return <MlgDriftEvalPage refreshSignal={refreshSignal} />;
      case 'mlg_learning_fed':
        return <MlgLearningFedPage refreshSignal={refreshSignal} />;
      case 'mlg_interventions':
        return <MlgInterventionPage refreshSignal={refreshSignal} />;
      case 'mlg_promotion':
        return <MlgPromotionPage refreshSignal={refreshSignal} />;
      case 'mlg_experiments':
        return <MlgExperimentsAuditPage refreshSignal={refreshSignal} />;
      case 'lab_overview':
        return <LabCommandCentrePage refreshSignal={refreshSignal} />;
      case 'lab_readiness':
        return <LabReadinessGuestsPage refreshSignal={refreshSignal} />;
      case 'lab_fixtures':
        return <LabFixtureStudioPage refreshSignal={refreshSignal} />;
      case 'lab_benchmarks':
        return <LabBenchmarksTwinPage refreshSignal={refreshSignal} />;
      case 'lab_recon':
        return <LabReconDatasetPage refreshSignal={refreshSignal} />;
      case 'lab_experiments':
        return <LabExperimentsPage refreshSignal={refreshSignal} />;
      case 'lab_audit':
        return <LabAuditExportsPage refreshSignal={refreshSignal} />;
      default:
        return <SocOverviewPage onNavigate={handleNavigate} refreshSignal={refreshSignal} />;
    }
  };

  return (
    <>
      <AppShell
        activePage={activePage}
        onNavigate={handleNavigate}
        breadcrumbs={breadcrumbs}
        backendOnline={backendOnline}
        wsConnected={wsConnected}
        monitorStatus={monitorStatus}
        pendingApprovalsCount={pendingApprovalsCount}
        unreadNotificationsCount={settings.notificationsEnabled ? unreadCount : 0}
        onOpenCommandPalette={(q) => {
          setPaletteInitialQuery(q || '');
          setPaletteOpen(true);
        }}
        onOpenNotificationDrawer={() => setNotifDrawerOpen(true)}
      >
        <ErrorBoundary onReset={() => setRefreshSignal((n) => n + 1)}>
          <Suspense
            fallback={
              <div className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                  <SkeletonCard />
                  <SkeletonCard />
                  <SkeletonCard />
                  <SkeletonCard />
                </div>
                <SkeletonTable rows={6} />
              </div>
            }
          >
            {renderPage()}
          </Suspense>
        </ErrorBoundary>
      </AppShell>

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        onNavigate={handleNavigate}
        incidents={incidentsSummary}
        hosts={hostsSummary}
        initialQuery={paletteInitialQuery}
      />

      <NotificationDrawer
        open={notifDrawerOpen}
        onClose={() => setNotifDrawerOpen(false)}
        notifications={notifications}
        onMarkRead={handleMarkNotifRead}
        onMarkAllRead={handleMarkAllRead}
        onNavigate={handleNavigate}
      />
    </>
  );
}
