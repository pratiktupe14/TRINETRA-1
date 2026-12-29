import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiDriftMonitorPage({ refreshSignal }) {
  return <IdiDataView title="Data & Model Drift Monitor" subtitle="Population Stability Index (PSI) — drift ≠ confirmed security incident" endpoint="/api/v3/anomaly-intelligence/drift" refreshSignal={refreshSignal} columns={[
    { key: 'report_id', label: 'Report' }, { key: 'feature_name', label: 'Feature' }, { key: 'psi', label: 'PSI' }, { key: 'shift_status', label: 'Status' }, { key: 'missingness_delta', label: 'Missing Δ' },
  ]} />;
}
