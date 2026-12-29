import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiCyberHealAdvisoryPage({ refreshSignal }) {
  return <IdiDataView title="CyberHeal AI Advisory" subtitle="Advisory-only handoffs (guardian_required=true, production_model_modified=false)" endpoint="/api/v3/anomaly-intelligence/advisories" refreshSignal={refreshSignal} columns={[
    { key: 'advisory_id', label: 'ID' }, { key: 'model_id', label: 'Model' }, { key: 'severity', label: 'Severity' },
    { key: 'guardian_required', label: 'Guardian' }, { key: 'remediation_authorized', label: 'Remediation' }, { key: 'production_model_modified', label: 'Prod Mod' },
  ]} />;
}
