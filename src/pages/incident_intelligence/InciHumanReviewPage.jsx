import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciHumanReviewPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Human Analyst Review"
      subtitle="Governed operator review & lifecycle transitions"
      endpoint="/api/v3/incident-intelligence/incidents"
      refreshSignal={refreshSignal}
      columns={[{ key: 'incident_id', label: 'Incident' }, { key: 'state', label: 'State' }, { key: 'severity', label: 'Severity' }, { key: 'updated_at', label: 'Updated' }]}
    />
  );
}
