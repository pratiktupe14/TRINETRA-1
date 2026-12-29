import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiEvalDashboardPage({ refreshSignal }) {
  return <IdiDataView title="Scientific Evaluation Dashboard" subtitle="Explicit denominators & INSUFFICIENT_GROUND_TRUTH disclosures" endpoint="/api/v3/anomaly-intelligence/models" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Model' }, { key: 'dataset_id', label: 'Dataset' }, { key: 'metrics', label: 'Evaluation' },
  ]} />;
}
