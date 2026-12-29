import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciAffectedAssetsPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Affected Asset Intelligence"
      subtitle="Evidence-backed pseudonymous asset scope"
      endpoint="/api/v3/incident-intelligence/entity-associations"
      refreshSignal={refreshSignal}
      columns={[{ key: 'association_id', label: 'Association' }, { key: 'status', label: 'Status' }, { key: 'confidence', label: 'Confidence' }, { key: 'justification', label: 'Basis' }]}
    />
  );
}
