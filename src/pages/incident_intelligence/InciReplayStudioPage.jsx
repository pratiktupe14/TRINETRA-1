import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciReplayStudioPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Incident Replay Studio"
      subtitle="Idempotent offline controlled fixture replay ledger"
      endpoint="/api/v3/incident-intelligence/replays"
      refreshSignal={refreshSignal}
      columns={[{ key: 'replay_id', label: 'Replay' }, { key: 'namespace', label: 'Namespace' }, { key: 'status', label: 'Status' }, { key: 'records_processed', label: 'Records' }, { key: 'duplicates_suppressed', label: 'Dups Suppressed' }]}
    />
  );
}
