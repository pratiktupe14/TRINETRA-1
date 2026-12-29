import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiDeepLearningLabPage({ refreshSignal }) {
  return <IdiDataView title="Deep Learning Research Lab" subtitle="M5-M10 architectures implemented; GPU training honestly BLOCKED_RESOURCE when C:<15GB or RAM<4GB" endpoint="/api/v3/anomaly-intelligence/neural-catalog" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Architecture' }, { key: 'family', label: 'Family' }, { key: 'input_type', label: 'Input' }, { key: 'causal', label: 'Causality' },
  ]} />;
}
