import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiAuditReportsPage({ refreshSignal }) {
  return <IdiDataView title="Identity Audit & Reports" subtitle="Append-only identity audit trail & SHA-256 export history" endpoint="/api/v3/identity-intelligence/exports" refreshSignal={refreshSignal} emptyText="No operator exports recorded yet." columns={[
    { key: 'export_id', label: 'Export ID' }, { key: 'format', label: 'Format' }, { key: 'row_count', label: 'Rows' },
    { key: 'size_bytes', label: 'Bytes' }, { key: 'output_sha256', label: 'SHA-256' }, { key: 'created_at', label: 'Timestamp' },
  ]} />;
}
