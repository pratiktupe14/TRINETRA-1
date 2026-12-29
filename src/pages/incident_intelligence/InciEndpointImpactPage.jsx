import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciEndpointImpactPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Endpoint Impact Analysis"
      subtitle="Authorized read-only endpoint evidence linkage"
      endpoint="/api/v3/incident-intelligence/sources"
      refreshSignal={refreshSignal}
      columns={[{ key: 'domain', label: 'Domain' }, { key: 'status', label: 'Status' }, { key: 'privacy', label: 'Privacy' }, { key: 'mutation_allowed', label: 'Mutation' }]}
    />
  );
}
