import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciNetworkImpactPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Network Impact Analysis"
      subtitle="Cross-domain network evidence correlations"
      endpoint="/api/v3/incident-intelligence/correlations"
      refreshSignal={refreshSignal}
      columns={[{ key: 'correlation_id', label: 'ID' }, { key: 'entity_ref', label: 'Entity' }, { key: 'outcome', label: 'Outcome' }, { key: 'confidence', label: 'Confidence' }]}
    />
  );
}
