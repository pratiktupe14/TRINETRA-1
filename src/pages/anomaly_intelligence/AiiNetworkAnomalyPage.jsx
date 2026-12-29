import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiNetworkAnomalyPage({ refreshSignal }) {
  return <IdiDataView title="Network Anomaly Intelligence" subtitle="Isolated research scoring over net_behaviour_v3 (CTU-13 S1)" endpoint="/api/v3/anomaly-intelligence/models" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Model' }, { key: 'domain', label: 'Domain' }, { key: 'feature_contract', label: 'Contract' }, { key: 'metrics', label: 'Evaluation' },
  ]} />;
}
