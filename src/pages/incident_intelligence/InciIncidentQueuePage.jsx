import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciIncidentQueuePage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Incident Queue"
      subtitle="Versioned unified incident envelopes"
      endpoint="/api/v3/incident-intelligence/incidents"
      refreshSignal={refreshSignal}
      columns={[{ key: 'incident_id', label: 'Incident' }, { key: 'title', label: 'Title' }, { key: 'state', label: 'State' }, { key: 'severity', label: 'Severity' }, { key: 'priority', label: 'Priority' }]}
    />
  );
}
