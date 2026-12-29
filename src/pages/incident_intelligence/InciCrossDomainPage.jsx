import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciCrossDomainPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Cross-Domain Correlation Explorer"
      subtitle="Multi-domain event-time association ledger"
      endpoint="/api/v3/incident-intelligence/correlations"
      refreshSignal={refreshSignal}
      columns={[{ key: 'correlation_id', label: 'ID' }, { key: 'source_namespace', label: 'Namespace' }, { key: 'window_key', label: 'Window' }, { key: 'outcome', label: 'Outcome' }]}
    />
  );
}
