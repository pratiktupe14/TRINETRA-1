import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiAuthActivityPage({ refreshSignal }) {
  return <IdiDataView title="Authentication Activity" subtitle="Aggregated authentication outcomes & device breadth over bounded windows" endpoint="/api/v3/identity-intelligence/auth-windows" refreshSignal={refreshSignal} columns={[
    { key: 'window_label', label: 'Window' }, { key: 'source_namespace', label: 'Namespace' }, { key: 'total_events', label: 'Total' },
    { key: 'success_count', label: 'Success' }, { key: 'failure_count', label: 'Failure' }, { key: 'unknown_count', label: 'Unknown' }, { key: 'unique_identities', label: 'Identities' },
  ]} />;
}
