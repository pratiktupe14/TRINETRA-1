import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiReplayStudioPage({ refreshSignal }) {
  return <IdiDataView title="Authentication Replay Studio" subtitle="Bounded streaming replay history (dedup, out-of-order & throughput)" endpoint="/api/v3/identity-intelligence/replays" refreshSignal={refreshSignal} columns={[
    { key: 'run_id', label: 'Run ID' }, { key: 'source_id', label: 'Source' }, { key: 'records_processed', label: 'Lines Read' },
    { key: 'accepted', label: 'Accepted' }, { key: 'duplicates_ignored', label: 'Dups' }, { key: 'elapsed_ms', label: 'Elapsed (ms)' },
  ]} />;
}
