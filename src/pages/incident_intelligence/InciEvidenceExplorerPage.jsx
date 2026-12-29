import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciEvidenceExplorerPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Unified Evidence Explorer"
      subtitle="Protected evidence inventory (HTTP 401 operator token required)"
      endpoint="/api/v3/incident-intelligence/evidence"
      refreshSignal={refreshSignal}
      columns={[{ key: 'evidence_id', label: 'Evidence' }, { key: 'source_domain', label: 'Domain' }, { key: 'evidence_class', label: 'Class' }, { key: 'severity', label: 'Severity' }]}
    />
  );
}
