import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiDatasetsPage({ refreshSignal }) {
  return <IdiDataView title="Research Dataset Explorer" subtitle="Approved offline dataset splits & leakage cleanliness" endpoint="/api/v3/anomaly-intelligence/splits" refreshSignal={refreshSignal} columns={[
    { key: 'dataset_id', label: 'Dataset' }, { key: 'strategy', label: 'Strategy' }, { key: 'train_count', label: 'Train' },
    { key: 'val_count', label: 'Val' }, { key: 'test_count', label: 'Test' }, { key: 'leakage_clean', label: 'Leakage Clean' },
  ]} />;
}
