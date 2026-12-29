import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiSessionIntelPage({ refreshSignal }) {
  return <IdiDataView title="Session Intelligence" subtitle="Honest session reconstruction status — zero fabricated session boundaries or cookies" endpoint="/api/v3/identity-intelligence/sessions" refreshSignal={refreshSignal} columns={[
    { key: 'source_namespace', label: 'Namespace' }, { key: 'status', label: 'Status' }, { key: 'reason', label: 'Reason' },
  ]} />;
}
