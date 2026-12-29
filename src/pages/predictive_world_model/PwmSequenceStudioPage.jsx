import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function PwmSequenceStudioPage({ refreshSignal }) {
  return <IdiDataView title="Temporal Sequence Studio" subtitle="Lazy session-isolated window specifications (ctx 8..64, K=1..10)" endpoint="/api/v3/predictive-world-model/datasets" refreshSignal={refreshSignal} columns={[{ key: 'dataset_id', label: 'Dataset' }, { key: 'sessions', label: 'Sessions' }, { key: 'time_unit', label: 'Unit' }, { key: 'median_dt', label: 'Median dt' }]} />;
}
