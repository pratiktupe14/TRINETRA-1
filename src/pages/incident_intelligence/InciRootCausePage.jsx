import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciRootCausePage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Root Cause Intelligence"
      subtitle="Ranked evidence-based hypotheses (correlation != proof)"
      endpoint="/api/v3/incident-intelligence/hypotheses"
      refreshSignal={refreshSignal}
      columns={[{ key: 'hypothesis_id', label: 'Hypothesis' }, { key: 'incident_id', label: 'Incident' }, { key: 'category', label: 'Category' }, { key: 'status', label: 'Status' }, { key: 'confidence', label: 'Confidence' }]}
    />
  );
}
