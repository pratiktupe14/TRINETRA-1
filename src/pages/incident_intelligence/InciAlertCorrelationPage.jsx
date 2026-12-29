import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciAlertCorrelationPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Alert Correlation Centre"
      subtitle="Indexed event-time cross-domain correlations"
      endpoint="/api/v3/incident-intelligence/correlations"
      refreshSignal={refreshSignal}
      columns={[{ key: 'correlation_id', label: 'Correlation' }, { key: 'window_key', label: 'Window' }, { key: 'outcome', label: 'Outcome' }, { key: 'confidence', label: 'Confidence' }]}
    />
  );
}
