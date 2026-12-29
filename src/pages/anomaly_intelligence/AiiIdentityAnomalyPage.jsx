import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiIdentityAnomalyPage({ refreshSignal }) {
  return <IdiDataView title="Identity Anomaly Intelligence" subtitle="Isolated auth_behaviour_v3 contract (pseudonymous only)" endpoint="/api/v3/anomaly-intelligence/feature-contracts" refreshSignal={refreshSignal} columns={[
    { key: 'id', label: 'Contract' }, { key: 'domain', label: 'Domain' }, { key: 'privacy', label: 'Privacy' }, { key: 'features', label: 'Features' },
  ]} />;
}
