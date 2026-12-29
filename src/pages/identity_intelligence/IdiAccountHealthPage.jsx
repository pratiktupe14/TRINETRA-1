import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiAccountHealthPage({ refreshSignal }) {
  return <IdiDataView title="Account Health Centre" subtitle="Account activity, ownership & stale entitlement status (controlled fixtures only)" endpoint="/api/v3/identity-intelligence/account-health" refreshSignal={refreshSignal} columns={[
    { key: 'identity_id', label: 'Identity ID' }, { key: 'state', label: 'State' }, { key: 'activity_status', label: 'Activity' },
    { key: 'mfa_status', label: 'MFA' }, { key: 'owner_assigned', label: 'Owner' }, { key: 'stale_entitlements', label: 'Stale' },
  ]} />;
}
