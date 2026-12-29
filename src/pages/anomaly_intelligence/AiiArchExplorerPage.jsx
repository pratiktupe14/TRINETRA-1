import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiArchExplorerPage({ refreshSignal }) {
  return <IdiDataView title="Model Architecture Explorer" subtitle="Statistical, Classical ML & Compact PyTorch Research Architectures" endpoint="/api/v3/anomaly-intelligence/models" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'ID' }, { key: 'family', label: 'Family' }, { key: 'feature_contract', label: 'Input Contract' }, { key: 'hardware', label: 'Hardware' },
  ]} />;
}
