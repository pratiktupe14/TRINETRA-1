import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiNetworkCorrPage({ refreshSignal }) {
  return <IdiDataView title="Identity & Network Correlation" subtitle="Phase 9.5 network linkage (shared LANL namespace only; zero cross-dataset transpose)" endpoint="/api/v3/identity-intelligence/correlations" refreshSignal={refreshSignal} columns={[
    { key: 'identity_id', label: 'Identity' }, { key: 'source_namespace', label: 'Namespace' }, { key: 'domain', label: 'Domain' }, { key: 'association_status', label: 'Status' }, { key: 'evidence_refs', label: 'Evidence' },
  ]} />;
}
