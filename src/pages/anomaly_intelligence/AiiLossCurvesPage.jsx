import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiLossCurvesPage({ refreshSignal }) {
  return <IdiDataView title="Training History & Loss Curves" subtitle="Honest status — zero fabricated neural loss curves while GPU training is blocked" endpoint="/api/v3/anomaly-intelligence/models" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Model' }, { key: 'lifecycle_state', label: 'Status' }, { key: 'limitations', label: 'Notes' },
  ]} />;
}
