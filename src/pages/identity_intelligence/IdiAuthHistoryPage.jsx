import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiAuthHistoryPage({ refreshSignal }) {
  return <IdiDataView title="Authentication History Explorer" subtitle="Token-protected pseudonymous authentication events (HTTP 401 enforced)" endpoint="/api/v3/identity-intelligence/auth-events" badge="AUTH_REQUIRED" refreshSignal={refreshSignal} emptyText="Authorize local operator token to view pseudonymous authentication events." columns={[
    { key: 'event_id', label: 'Event ID' }, { key: 'identity_id', label: 'Identity' }, { key: 'source_namespace', label: 'Namespace' },
    { key: 'auth_category', label: 'Category' }, { key: 'outcome', label: 'Outcome' }, { key: 'data_quality', label: 'Quality' },
  ]} />;
}
