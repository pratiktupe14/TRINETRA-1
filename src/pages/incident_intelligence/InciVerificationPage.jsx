import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciVerificationPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Verification Planning"
      subtitle="Read-only verification criteria before incident closure"
      endpoint="/api/v3/incident-intelligence/response-plans"
      refreshSignal={refreshSignal}
      columns={[{ key: 'plan_id', label: 'Plan' }, { key: 'incident_id', label: 'Incident' }, { key: 'guardian_required', label: 'Guardian Req' }]}
    />
  );
}
