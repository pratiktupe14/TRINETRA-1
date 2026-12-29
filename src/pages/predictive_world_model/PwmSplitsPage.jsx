import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function PwmSplitsPage({ refreshSignal }) {
  return <IdiDataView title="Training & Evaluation Splits" subtitle="Zero-overlap chronological session-isolated partitions" endpoint="/api/v3/predictive-world-model/datasets" refreshSignal={refreshSignal} columns={[{ key: 'dataset_id', label: 'Dataset' }, { key: 'rows', label: 'Rows' }, { key: 'sessions', label: 'Sessions' }, { key: 'checkpoint_sha256', label: 'Hash' }]} />;
}
