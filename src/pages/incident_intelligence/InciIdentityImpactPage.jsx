import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciIdentityImpactPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Identity Impact Analysis"
      subtitle="Namespace-isolated pseudonymous identity scope"
      endpoint="/api/v3/incident-intelligence/entity-associations"
      refreshSignal={refreshSignal}
      columns={[{ key: 'entity_a', label: 'Entity A' }, { key: 'namespace_a', label: 'Namespace' }, { key: 'status', label: 'Status' }, { key: 'confidence', label: 'Confidence' }]}
    />
  );
}
