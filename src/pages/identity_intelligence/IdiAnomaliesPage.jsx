import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiAnomaliesPage({ refreshSignal }) {
  return <IdiDataView title="Identity Anomaly Explorer" subtitle="Statistical deviations with benign alternatives & missing evidence (never auto-confirmed compromise)" endpoint="/api/v3/identity-intelligence/anomalies" refreshSignal={refreshSignal} emptyText="Zero deviations above 3.5× MAD threshold in current bounded windows." columns={[
    { key: 'evidence_id', label: 'Evidence' }, { key: 'identity_id', label: 'Identity' }, { key: 'window_label', label: 'Window' },
    { key: 'observed_value', label: 'Observed' }, { key: 'status', label: 'Status' }, { key: 'severity', label: 'Severity' },
  ]} />;
}
