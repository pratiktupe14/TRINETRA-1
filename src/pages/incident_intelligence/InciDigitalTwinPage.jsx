import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciDigitalTwinPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Incident Digital Twin"
      subtitle="Versioned IncidentTwinState snapshots"
      endpoint="/api/v3/incident-intelligence/digital-twin"
      refreshSignal={refreshSignal}
      columns={[{ key: 'twin_snapshot_id', label: 'Snapshot' }, { key: 'incident_id', label: 'Incident' }, { key: 'incident_version', label: 'Version' }, { key: 'created_at', label: 'Captured' }]}
    />
  );
}
