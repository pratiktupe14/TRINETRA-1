import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function PwmLeakageAuditPage({ refreshSignal }) {
  return <IdiDataView title="Data Leakage Audit" subtitle="Automated leakage checks + negative controlled fixtures" endpoint="/api/v3/predictive-world-model/horizon-metrics?horizon=1" refreshSignal={refreshSignal} columns={[{ key: 'model', label: 'Model' }, { key: 'n_targets', label: 'Targets' }, { key: 'train_naive_mae', label: 'Train Naive MAE' }, { key: 'mase', label: 'MASE' }]} />;
}
