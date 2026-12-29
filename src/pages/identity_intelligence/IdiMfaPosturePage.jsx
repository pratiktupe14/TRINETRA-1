import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiMfaPosturePage({ refreshSignal }) {
  return <IdiDataView title="MFA & Authentication Posture" subtitle="Explicit administrative MFA posture — never inferred from ordinary login logs" endpoint="/api/v3/identity-intelligence/account-health" refreshSignal={refreshSignal} columns={[
    { key: 'identity_id', label: 'Identity ID' }, { key: 'mfa_status', label: 'MFA Status' }, { key: 'state', label: 'Verification' }, { key: 'findings', label: 'Findings' },
  ]} />;
}
