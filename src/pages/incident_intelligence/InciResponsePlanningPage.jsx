import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciResponsePlanningPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Response Planning Workspace"
      subtitle="Advisory-only defensive investigation plans"
      endpoint="/api/v3/incident-intelligence/response-plans"
      refreshSignal={refreshSignal}
      columns={[{ key: 'plan_id', label: 'Plan' }, { key: 'incident_id', label: 'Incident' }, { key: 'created_at', label: 'Created' }]}
    />
  );
}
