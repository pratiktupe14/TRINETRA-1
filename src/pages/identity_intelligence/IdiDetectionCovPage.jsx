import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiDetectionCovPage({ refreshSignal }) {
  return <IdiDataView title="Identity Detection Coverage" subtitle="Phase 9.3.1 compatibility matrix (zero invented Windows Event IDs; Elastic quarantined)" endpoint="/api/v3/identity-intelligence/detection-compatibility" refreshSignal={refreshSignal} columns={[
    { key: 'rule_family', label: 'Rule Family' }, { key: 'source', label: 'Source' }, { key: 'outcome', label: 'Outcome' }, { key: 'note', label: 'Note' },
  ]} />;
}
