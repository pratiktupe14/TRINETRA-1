import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiUebaPage({ refreshSignal }) {
  return <IdiDataView title="User & Entity Behaviour Analytics" subtitle="Causal past-only baselines with warm-up gating & zero-MAD fallback" endpoint="/api/v3/identity-intelligence/baselines" refreshSignal={refreshSignal} columns={[
    { key: 'scope_id', label: 'Namespace' }, { key: 'scope_type', label: 'Scope' }, { key: 'metric_name', label: 'Metric' },
    { key: 'samples_count', label: 'Samples' }, { key: 'median_val', label: 'Median' }, { key: 'p95_val', label: 'P95' }, { key: 'status', label: 'Status' },
  ]} />;
}
