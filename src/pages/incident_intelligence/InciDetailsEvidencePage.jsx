import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciDetailsEvidencePage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Incident Details & Evidence"
      subtitle="Protected evidence drill-down & integrity provenance"
      endpoint="/api/v3/incident-intelligence/incidents"
      refreshSignal={refreshSignal}
      columns={[{ key: 'incident_id', label: 'Incident' }, { key: 'source_namespace', label: 'Namespace' }, { key: 'evidence_completeness', label: 'Completeness' }, { key: 'updated_at', label: 'Updated' }]}
    />
  );
}
