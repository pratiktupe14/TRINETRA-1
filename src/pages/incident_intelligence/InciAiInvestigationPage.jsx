import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciAiInvestigationPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="AI-Assisted Investigation"
      subtitle="Read-only Phase 9.7.1 anomaly intelligence inputs"
      endpoint="/api/v3/anomaly-intelligence/training/jobs?limit=30"
      refreshSignal={refreshSignal}
      columns={[{ key: 'arch', label: 'Model' }, { key: 'seed', label: 'Seed' }, { key: 'device_used', label: 'Device' }, { key: 'best_val_loss', label: 'Val Loss' }]}
    />
  );
}
