import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiShadowMonitorPage({ refreshSignal }) {
  return <IdiDataView title="Shadow Inference Monitor" subtitle="Token-protected shadow comparison log (SHADOW_RESEARCH_DISABLED default)" endpoint="/api/v3/anomaly-intelligence/shadow-events" badge="AUTH_REQUIRED" refreshSignal={refreshSignal} emptyText="Authorize operator token to inspect shadow comparison records." columns={[
    { key: 'event_id', label: 'Event' }, { key: 'model_id', label: 'Candidate' }, { key: 'baseline_id', label: 'Baseline' },
    { key: 'candidate_score', label: 'Cand Score' }, { key: 'baseline_score', label: 'Base Score' }, { key: 'latency_ms', label: 'Latency (ms)' },
  ]} />;
}
