import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciReportsAuditPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Incident Reports & Audit"
      subtitle="Protected append-only audit trail & redacted exports"
      endpoint="/api/v3/incident-intelligence/audit"
      refreshSignal={refreshSignal}
      columns={[{ key: 'audit_id', label: 'ID' }, { key: 'action_type', label: 'Action' }, { key: 'actor', label: 'Actor' }, { key: 'summary', label: 'Summary' }]}
    />
  );
}
