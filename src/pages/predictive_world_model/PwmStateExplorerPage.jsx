import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function PwmStateExplorerPage({ refreshSignal }) {
  return <IdiDataView title="Network State Explorer" subtitle="Verified materialized datasets & temporal semantics" endpoint="/api/v3/predictive-world-model/datasets" refreshSignal={refreshSignal} columns={[{ key: 'dataset_id', label: 'Dataset' }, { key: 'rows', label: 'Rows' }, { key: 'dim', label: 'Dim' }, { key: 'usable_dims', label: 'Usable' }, { key: 'constant_dims', label: 'Const' }]} />;
}
