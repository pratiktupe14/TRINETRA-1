import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiPrivGovernancePage({ refreshSignal }) {
  return <IdiDataView title="Privileged Account Governance" subtitle="Read-only role assignments, SoD conflicts & overdue reviews (zero privilege modification)" endpoint="/api/v3/identity-intelligence/access-reviews" refreshSignal={refreshSignal} columns={[
    { key: 'identity_id', label: 'Identity ID' }, { key: 'role_category', label: 'Role' }, { key: 'review_status', label: 'Status' },
    { key: 'sod_conflict', label: 'SoD Conflict' }, { key: 'overdue', label: 'Overdue' }, { key: 'recommendation', label: 'Recommendation' },
  ]} />;
}
