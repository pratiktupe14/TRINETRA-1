import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiComparisonPage({ refreshSignal }) {
  return <IdiDataView title="Model Comparison Centre" subtitle="Side-by-side comparison across identical purged evaluation partitions" endpoint="/api/v3/anomaly-intelligence/models" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Model' }, { key: 'lifecycle_state', label: 'State' }, { key: 'metrics', label: 'Measured Metrics' },
  ]} />;
}
