import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function PwmMultiHorizonPage({ refreshSignal }) {
  return <IdiDataView title="Multi-Horizon Forecast Explorer" subtitle="K=1, 3, 5, 10 exact MASE & persistence-relative metrics" endpoint="/api/v3/predictive-world-model/horizon-metrics" refreshSignal={refreshSignal} columns={[{ key: 'model', label: 'Model' }, { key: 'horizon', label: 'K' }, { key: 'mae', label: 'MAE' }, { key: 'mase', label: 'MASE' }, { key: 'active_mae', label: 'Active MAE' }]} />;
}
