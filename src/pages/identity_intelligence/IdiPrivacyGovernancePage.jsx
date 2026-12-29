import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiPrivacyGovernancePage({ refreshSignal }) {
  return <IdiDataView title="Identity Privacy & Governance" subtitle="Scoped authorizations, TTL expiry & zero-credential storage controls" endpoint="/api/v3/identity-intelligence/authorizations" refreshSignal={refreshSignal} columns={[
    { key: 'authorization_id', label: 'Auth ID' }, { key: 'approved_source', label: 'Source' }, { key: 'state', label: 'State' },
    { key: 'operator', label: 'Operator' }, { key: 'expires_at', label: 'Expires' },
  ]} />;
}
