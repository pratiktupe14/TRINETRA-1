import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiSplitsPage({ refreshSignal }) {
  return <IdiDataView title="Training & Validation Splits" subtitle="Chronological purged 70/15/15 split manifests" endpoint="/api/v3/anomaly-intelligence/splits" refreshSignal={refreshSignal} columns={[
    { key: 'split_id', label: 'Split ID' }, { key: 'dataset_id', label: 'Dataset' }, { key: 'strategy', label: 'Strategy' },
    { key: 'train_count', label: 'Train' }, { key: 'val_count', label: 'Val' }, { key: 'test_count', label: 'Test' },
  ]} />;
}
