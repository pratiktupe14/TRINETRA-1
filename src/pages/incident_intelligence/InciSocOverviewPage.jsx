import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciSocOverviewPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Security Operations Overview"
      subtitle="Cross-domain read-only readiness across 10 TRINETRA domains"
      endpoint="/api/v3/incident-intelligence/sources"
      refreshSignal={refreshSignal}
      columns={[{ key: 'domain', label: 'Domain' }, { key: 'label', label: 'Subsystem' }, { key: 'status', label: 'Status' }, { key: 'mode', label: 'Mode' }]}
    />
  );
}
