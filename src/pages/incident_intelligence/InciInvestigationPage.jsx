import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciInvestigationPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Incident Investigation Workspace"
      subtitle="Evidence-linked investigations & lifecycle state"
      endpoint="/api/v3/incident-intelligence/incidents"
      refreshSignal={refreshSignal}
      columns={[{ key: 'incident_id', label: 'Incident' }, { key: 'category', label: 'Category' }, { key: 'state', label: 'State' }, { key: 'confidence', label: 'Confidence' }]}
    />
  );
}
