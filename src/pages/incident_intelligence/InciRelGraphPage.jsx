import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciRelGraphPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Incident Relationship Graph"
      subtitle="Private isolated incident graph (zero offensive paths)"
      endpoint="/api/v3/incident-intelligence/correlations"
      refreshSignal={refreshSignal}
      columns={[{ key: 'correlation_id', label: 'Edge ID' }, { key: 'evidence_a_id', label: 'From' }, { key: 'evidence_b_id', label: 'To' }, { key: 'outcome', label: 'Relation' }]}
    />
  );
}
