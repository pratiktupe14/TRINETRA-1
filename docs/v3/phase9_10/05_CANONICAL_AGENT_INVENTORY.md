# Canonical 14-Agent Inventory

| # | Agent ID | Stage | Authority | Input → Output | Timeout | Failure Handling |
| --- | --- | --- | --- | --- | --- | --- |
| 01 | IntakeAgent | EVIDENCE_INTAKE | ADVISORY_ONLY | IncidentEnvelope → WorkflowCreated | 5.0s | REJECT_MALFORMED |
| 02 | SentinelAgent | ANOMALY_EXTRACTION | ADVISORY_ONLY | EvidenceBundle → AnomalySignals | 10.0s | MARK_MISSING_EVIDENCE |
| 03 | ThreatIntelAgent | CONTEXT_ENRICHMENT | READ_ONLY | EntityIndicators → EnrichedContext | 10.0s | CONTINUE_READ_ONLY |
| 04 | DiagnosisAgent | TRIAGE_AND_DIAGNOSIS | ADVISORY_ONLY | EvidenceSet → DiagnosisResult | 12.0s | ESCALATE_UNKNOWN |
| 05 | CausorAgent | ROOT_CAUSE_HYPOTHESES | ADVISORY_ONLY | DiagnosisResult → RankedHypotheses | 12.0s | UNKNOWN_CAUSE |
| 06 | PlannerAgent | INVESTIGATION_PLANNING | ADVISORY_ONLY | RankedHypotheses → RecoveryPlan | 10.0s | PROPOSE_HUMAN_REVIEW |
| 07 | GuardianAgent | SAFETY_POLICY_GATE | POLICY_DENY_OR_ESCALATE | RecoveryPlan → GuardianDecision | 5.0s | DEFAULT_DENY |
| 08 | ApprovalGate | HUMAN_REVIEW_GATE | HUMAN_REQUIRED | GuardianDecision → ApprovalRecord | 300.0s | EXPIRE_BLOCK |
| 09 | ExecutorAgent | SIMULATION_ONLY_EXECUTION | HOST_DISABLED | ApprovedPlan → FixtureExecResult | 15.0s | TRIGGER_ROLLBACK |
| 10 | VerifierAgent | VERIFICATION_PLANNING | READ_ONLY | FixtureExecResult → VerificationRecord | 10.0s | VERIFICATION_FAILED |
| 11 | FinalStatusAgent | LIFECYCLE_CLOSURE | ADVISORY_ONLY | VerificationRecord → WorkflowTerminalState | 5.0s | ESCALATE |
| 12 | ScribeAgent | AUDIT_DOCUMENTATION | APPEND_ONLY | WorkflowEvents → AuditChainEntries | 5.0s | HALT_ON_WRITE_ERROR |
| 13 | ReflectiveLearningAgent | POST_INCIDENT_LEARNING | NO_AUTO_RETRAIN | CompletedWorkflow → LearningRecord | 10.0s | QUEUE_MANUAL_REVIEW |
| 14 | CommanderAgent | WORKFLOW_COORDINATION | BOUNDED_NO_REMEDIATION | WorkflowQueue → SupervisedSchedule | 60.0s | EMERGENCY_STOP |
