import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiClassicalLabPage({ refreshSignal }) {
  return <IdiDataView title="Classical ML Research Lab" subtitle="M1 Isolation Forest, M2 LOF Novelty, M3 One-Class SVM, M4 PCA Reconstruction" endpoint="/api/v3/anomaly-intelligence/models" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Model' }, { key: 'family', label: 'Family' }, { key: 'hardware', label: 'HW' },
    { key: 'lifecycle_state', label: 'State' }, { key: 'checkpoint_sha256', label: 'SHA-256' }, { key: 'metrics', label: 'Evaluation' },
  ]} />;
}
