import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiModelRegistryPage({ refreshSignal }) {
  return <IdiDataView title="AI Model Registry" subtitle="Candidate lifecycle governance — production promotion strictly disabled" endpoint="/api/v3/anomaly-intelligence/models" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Model ID' }, { key: 'architecture', label: 'Arch' }, { key: 'domain', label: 'Domain' },
    { key: 'feature_contract', label: 'Contract' }, { key: 'lifecycle_state', label: 'State' }, { key: 'checkpoint_sha256', label: 'Checksum' },
  ]} />;
}
