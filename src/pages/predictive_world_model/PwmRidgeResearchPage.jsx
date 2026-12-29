import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function PwmRidgeResearchPage({ refreshSignal }) {
  return <IdiDataView title="Ridge Forecasting Research" subtitle="Bounded multivariate Ridge direct & residual state-delta models" endpoint="/api/v3/predictive-world-model/horizon-metrics" refreshSignal={refreshSignal} columns={[{ key: 'model', label: 'Model' }, { key: 'horizon', label: 'K' }, { key: 'mae', label: 'MAE' }, { key: 'rmse', label: 'RMSE' }, { key: 'improvement_vs_persistence_mae_pct', label: 'Imp %' }]} />;
}
