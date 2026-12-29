import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiEnsemblePage({ refreshSignal }) {
  return <IdiDataView title="Ensemble Research Centre" subtitle="M11 governed z-normalized average over compatible M1–M4 candidates" endpoint="/api/v3/anomaly-intelligence/models" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Model' }, { key: 'family', label: 'Family' }, { key: 'lifecycle_state', label: 'State' }, { key: 'metrics', label: 'Metrics' },
  ]} />;
}
