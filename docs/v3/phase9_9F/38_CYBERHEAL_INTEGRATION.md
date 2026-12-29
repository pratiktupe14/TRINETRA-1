# CyberHeal 14-Role Integration

```json
{
  "advisory_id": "acadv_468ff043bacc",
  "scenario_id": "F05",
  "candidate_action": "RESTORE_FIXTURE_BACKUP",
  "recommendation_status": "RECOMMENDED_FOR_REVIEW",
  "canonical_roles_count": 14,
  "roles_reused": [
    {
      "role": "IntakeAgent",
      "stage": "EVIDENCE_INTAKE",
      "authority": "ADVISORY_ONLY"
    },
    {
      "role": "SentinelAgent",
      "stage": "ANOMALY_EXTRACTION",
      "authority": "ADVISORY_ONLY"
    },
    {
      "role": "ThreatIntelAgent",
      "stage": "CONTEXT_ENRICHMENT",
      "authority": "READ_ONLY"
    },
    {
      "role": "DiagnosisAgent",
      "stage": "TRIAGE_AND_DIAGNOSIS",
      "authority": "ADVISORY_ONLY"
    },
    {
      "role": "CausorAgent",
      "stage": "ROOT_CAUSE_HYPOTHESES",
      "authority": "ADVISORY_ONLY"
    },
    {
      "role": "PlannerAgent",
      "stage": "INVESTIGATION_PLANNING",
      "authority": "ADVISORY_ONLY"
    },
    {
      "role": "GuardianAgent",
      "stage": "SAFETY_POLICY_GATE",
      "authority": "POLICY_DENY_OR_ESCALATE"
    },
    {
      "role": "ApprovalGate",
      "stage": "HUMAN_REVIEW_GATE",
      "authority": "HUMAN_REQUIRED"
    },
    {
      "role": "ExecutorAgent",
      "stage": "SIMULATION_ONLY_EXECUTION",
      "authority": "HOST_DISABLED"
    },
    {
      "role": "VerifierAgent",
      "stage": "VERIFICATION_PLANNING",
      "authority": "READ_ONLY"
    },
    {
      "role": "FinalStatusAgent",
      "stage": "LIFECYCLE_CLOSURE",
      "authority": "ADVISORY_ONLY"
    },
    {
      "role": "ScribeAgent",
      "stage": "AUDIT_DOCUMENTATION",
      "authority": "APPEND_ONLY"
    },
    {
      "role": "ReflectiveLearningAgent",
      "stage": "POST_INCIDENT_LEARNING",
      "authority": "NO_AUTO_RETRAIN"
    },
    {
      "role": "CommanderAgent",
      "stage": "WORKFLOW_COORDINATION",
      "authority": "BOUNDED_NO_REMEDIATION"
    }
  ],
  "guardian_required": true,
  "host_execution_enabled": false,
  "account_mutation_enabled": false,
  "production_remediation": false,
  "production_promotion_enabled": false,
  "auto_retrain_enabled": false,
  "incident_auto_close_allowed": false,
  "reflective_learning_tag": "GOVERNED_RESEARCH_EXPERIENCE"
}
```
