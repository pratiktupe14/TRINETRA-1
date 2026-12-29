import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiEndpointAnomalyPage({ refreshSignal }) {
  return <IdiDataView title="Endpoint Anomaly Intelligence" subtitle="Isolated endpoint_health_v3 contract (zero cross-domain feature mixing)" endpoint="/api/v3/anomaly-intelligence/feature-contracts" refreshSignal={refreshSignal} columns={[
    { key: 'id', label: 'Contract' }, { key: 'domain', label: 'Domain' }, { key: 'features', label: 'Features' },
  ]} />;
}
