import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function PwmExternalGenPage({ refreshSignal }) {
  return <IdiDataView title="External Generalization" subtitle="Top-15 error dimensions & cross-dataset attribution" endpoint="/api/v3/predictive-world-model/feature-errors" refreshSignal={refreshSignal} columns={[{ key: 'index', label: 'Idx' }, { key: 'feature', label: 'Feature' }, { key: 'mae', label: 'K=1 MAE' }, { key: 'constant_in_train', label: 'Const Train' }]} />;
}
