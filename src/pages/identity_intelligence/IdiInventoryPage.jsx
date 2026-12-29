import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiInventoryPage({ refreshSignal }) {
  return <IdiDataView title="Identity Inventory" subtitle="Pseudonymous, namespace-isolated identities (never auto-promoted to TRINETRA app users)" endpoint="/api/v3/identity-intelligence/identities" refreshSignal={refreshSignal} columns={[
    { key: 'identity_id', label: 'Identity ID' }, { key: 'source_namespace', label: 'Namespace' }, { key: 'classification', label: 'Class' },
    { key: 'auth_total', label: 'Auth Total' }, { key: 'auth_success', label: 'Success' }, { key: 'auth_failure', label: 'Failure' }, { key: 'unique_devices', label: 'Devices' },
  ]} />;
}
