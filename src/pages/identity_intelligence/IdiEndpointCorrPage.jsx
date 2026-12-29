import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiEndpointCorrPage({ refreshSignal }) {
  return <IdiDataView title="Identity & Endpoint Correlation" subtitle="Phase 9.4 endpoint linkage with explicit conflicts & namespace honesty" endpoint="/api/v3/identity-intelligence/correlations" refreshSignal={refreshSignal} columns={[
    { key: 'identity_id', label: 'Identity' }, { key: 'domain', label: 'Domain' }, { key: 'association_status', label: 'Association' }, { key: 'conflicts', label: 'Conflicts' },
  ]} />;
}
