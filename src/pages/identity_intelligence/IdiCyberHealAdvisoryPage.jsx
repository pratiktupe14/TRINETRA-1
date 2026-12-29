import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiCyberHealAdvisoryPage({ refreshSignal }) {
  return <IdiDataView title="CyberHeal Identity Advisory" subtitle="Advisory-only recovery packets (guardian_required=true, account_mutation_enabled=false)" endpoint="/api/v3/identity-intelligence/cyberheal-advisories" refreshSignal={refreshSignal} columns={[
    { key: 'advisory_id', label: 'Advisory ID' }, { key: 'title', label: 'Title' }, { key: 'severity', label: 'Severity' },
    { key: 'guardian_required', label: 'Guardian' }, { key: 'account_mutation_enabled', label: 'Account Mut.' }, { key: 'recommendation', label: 'Recommendation' },
  ]} />;
}
