import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiSourceRegistryPage({ refreshSignal }) {
  return <IdiDataView title="Identity Source Registry" subtitle="Honest classification of LANL, LogHub OpenSSH/Linux & non-auth Windows CBS logs" endpoint="/api/v3/identity-intelligence/sources" refreshSignal={refreshSignal} columns={[
    { key: 'source_id', label: 'Source ID' }, { key: 'display_name', label: 'Name' }, { key: 'namespace', label: 'Namespace' },
    { key: 'classification', label: 'Classification' }, { key: 'timestamp_semantics', label: 'Timestamps' }, { key: 'has_labels', label: 'Labels' },
  ]} />;
}
