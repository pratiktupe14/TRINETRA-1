import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiDigitalTwinPage({ refreshSignal }) {
  return <IdiDataView title="Identity Digital Twin" subtitle="Versioned IdentityTwinState separating OBSERVED, ESTIMATED, SIMULATED, PREDICTED & MISSING" endpoint="/api/v3/identity-intelligence/digital-twin" refreshSignal={refreshSignal} columns={[
    { key: 'snapshot_id', label: 'Snapshot ID' }, { key: 'source_namespace', label: 'Namespace' }, { key: 'state_origin', label: 'Origin' },
    { key: 'created_at', label: 'Created' }, { key: 'payload', label: 'State Summary' },
  ]} />;
}
