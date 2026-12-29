import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function PwmStatBaselinesPage({ refreshSignal }) {
  return <IdiDataView title="Statistical Baseline Comparison" subtitle="B0 Persistence, B1 Expanding, B2 Rolling Mean, B3 Median, B4 EWMA" endpoint="/api/v3/predictive-world-model/horizon-metrics?horizon=1" refreshSignal={refreshSignal} columns={[{ key: 'model', label: 'Model' }, { key: 'mae', label: 'MAE' }, { key: 'rmse', label: 'RMSE' }, { key: 'relative_mae', label: 'Rel MAE' }, { key: 'improvement_vs_persistence_mae_pct', label: 'Imp %' }]} />;
}
