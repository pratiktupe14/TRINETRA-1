import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiReportsAuditPage({ refreshSignal }) {
  return <IdiDataView title="AI Research Reports & Audit" subtitle="Append-only research execution audit trail" endpoint="/api/v3/anomaly-intelligence/audit" refreshSignal={refreshSignal} columns={[
    { key: 'created_at', label: 'Timestamp' }, { key: 'action_type', label: 'Action' }, { key: 'actor', label: 'Actor' }, { key: 'summary', label: 'Summary' },
  ]} />;
}
