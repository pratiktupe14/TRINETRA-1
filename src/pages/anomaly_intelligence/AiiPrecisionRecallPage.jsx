import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiPrecisionRecallPage({ refreshSignal }) {
  return <IdiDataView title="Precision & Recall Analytics" subtitle="Conditional vs end-to-end denominators strictly preserved" endpoint="/api/v3/anomaly-intelligence/models" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Model' }, { key: 'metrics', label: 'Metrics' }, { key: 'limitations', label: 'Limitations' },
  ]} />;
}
