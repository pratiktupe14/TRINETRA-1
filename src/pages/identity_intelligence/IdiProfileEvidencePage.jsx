import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiProfileEvidencePage({ refreshSignal }) {
  return <IdiDataView title="Identity Profile & Evidence" subtitle="Confidence, management status, first/last observations & health evidence per identity" endpoint="/api/v3/identity-intelligence/identities" refreshSignal={refreshSignal} columns={[
    { key: 'identity_id', label: 'Identity ID' }, { key: 'management_status', label: 'Managed' }, { key: 'health_state', label: 'Health' },
    { key: 'confidence', label: 'Confidence' }, { key: 'first_seen_label', label: 'First Seen' }, { key: 'last_seen_label', label: 'Last Seen' },
  ]} />;
}
