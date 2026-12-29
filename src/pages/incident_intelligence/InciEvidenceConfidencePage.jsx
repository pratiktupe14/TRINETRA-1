import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciEvidenceConfidencePage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Evidence Confidence Centre"
      subtitle="Completeness, missing fields & deduplication decisions"
      endpoint="/api/v3/incident-intelligence/dedup-log"
      refreshSignal={refreshSignal}
      columns={[{ key: 'evidence_id', label: 'Evidence' }, { key: 'decision', label: 'Decision' }, { key: 'reason', label: 'Reason' }, { key: 'created_at', label: 'Timestamp' }]}
    />
  );
}
