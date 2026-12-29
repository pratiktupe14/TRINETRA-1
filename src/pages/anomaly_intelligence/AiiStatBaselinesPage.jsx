import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiStatBaselinesPage({ refreshSignal }) {
  return <IdiDataView title="Statistical Baseline Explorer" subtitle="B0 Persistence, B1 Median/MAD, B2 EWMA, B3 Percentile95, B4 Seasonal12" endpoint="/api/v3/anomaly-intelligence/models" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Baseline' }, { key: 'family', label: 'Family' }, { key: 'lifecycle_state', label: 'State' }, { key: 'metrics', label: 'Metrics' },
  ]} />;
}
