import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiLeakageAuditPage({ refreshSignal }) {
  return <IdiDataView title="Dataset Quality & Leakage Audit" subtitle="Zero index overlap, strict temporal ordering & train-only scaling verification" endpoint="/api/v3/anomaly-intelligence/splits" refreshSignal={refreshSignal} columns={[
    { key: 'split_id', label: 'Split Hash' }, { key: 'leakage_clean', label: 'Clean' }, { key: 'manifest', label: 'Audit Manifest' },
  ]} />;
}
