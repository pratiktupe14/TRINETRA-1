import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciTimelinePage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Incident Timeline"
      subtitle="Event-time vs ingestion-time replay tracking"
      endpoint="/api/v3/incident-intelligence/replays"
      refreshSignal={refreshSignal}
      columns={[{ key: 'replay_id', label: 'Replay' }, { key: 'namespace', label: 'Namespace' }, { key: 'records_processed', label: 'Processed' }, { key: 'duplicates_suppressed', label: 'Dedup Suppressed' }]}
    />
  );
}
