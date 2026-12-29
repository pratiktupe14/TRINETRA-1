import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiGovernanceSafetyPage({ refreshSignal }) {
  return <IdiDataView title="Model Governance & Safety" subtitle="Production promotion strictly blocked during Phase 9.7" endpoint="/api/v3/anomaly-intelligence/models" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Model' }, { key: 'lifecycle_state', label: 'Lifecycle State' }, { key: 'hardware', label: 'Hardware' }, { key: 'limitations', label: 'Governance Notes' },
  ]} />;
}
