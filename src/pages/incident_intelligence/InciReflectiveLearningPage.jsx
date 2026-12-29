import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciReflectiveLearningPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Reflective Learning Insights"
      subtitle="Post-incident learning records (auto_retrain_enabled=False)"
      endpoint="/api/v3/incident-intelligence/reflective-learning"
      refreshSignal={refreshSignal}
      columns={[{ key: 'learning_id', label: 'Learning ID' }, { key: 'incident_id', label: 'Incident' }, { key: 'outcome', label: 'Outcome' }, { key: 'auto_retrain_enabled', label: 'Auto-Retrain' }]}
    />
  );
}
