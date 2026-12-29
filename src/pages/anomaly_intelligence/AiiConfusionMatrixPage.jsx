import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiConfusionMatrixPage({ refreshSignal }) {
  return <IdiDataView title="Confusion Matrix Explorer" subtitle="Zero-positive slices never report fabricated TP/FN or ROC-AUC" endpoint="/api/v3/anomaly-intelligence/models" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Model' }, { key: 'metrics', label: 'Ground Truth & Alert Counts' },
  ]} />;
}
