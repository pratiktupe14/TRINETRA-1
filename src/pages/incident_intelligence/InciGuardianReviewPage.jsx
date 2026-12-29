import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciGuardianReviewPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Guardian Review Centre"
      subtitle="Mandatory Guardian & human-approval policy gate"
      endpoint="/api/v3/incident-intelligence/response-plans"
      refreshSignal={refreshSignal}
      columns={[{ key: 'plan_id', label: 'Plan' }, { key: 'incident_id', label: 'Incident' }, { key: 'guardian_required', label: 'Guardian' }, { key: 'remediation_authorized', label: 'Auto-Remediate' }]}
    />
  );
}
