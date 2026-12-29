import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciRiskSeverityPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Risk & Severity Analysis"
      subtitle="Transparent heuristic severity & priority (not probability)"
      endpoint="/api/v3/incident-intelligence/incidents"
      refreshSignal={refreshSignal}
      columns={[{ key: 'incident_id', label: 'Incident' }, { key: 'severity', label: 'Severity' }, { key: 'priority', label: 'Priority' }, { key: 'confidence', label: 'Confidence' }]}
    />
  );
}
