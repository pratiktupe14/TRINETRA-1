import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciCyberHealWorkflowPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="CyberHeal Investigation Workflow"
      subtitle="Canonical 14-role advisory handoff (no duplicate agents)"
      endpoint="/api/v3/incident-intelligence/cyberheal-roles"
      refreshSignal={refreshSignal}
      columns={[{ key: 'role', label: 'Role' }, { key: 'stage', label: 'Stage' }, { key: 'authority', label: 'Authority' }]}
    />
  );
}
