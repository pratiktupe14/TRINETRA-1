import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiUncertaintyPage({ refreshSignal }) {
  return <IdiDataView title="Uncertainty & OOD Monitor" subtitle="Abstention on insufficient ground truth, missingness & distribution shift" endpoint="/api/v3/anomaly-intelligence/drift" refreshSignal={refreshSignal} columns={[
    { key: 'feature_name', label: 'Feature' }, { key: 'psi', label: 'PSI' }, { key: 'shift_status', label: 'Shift Status' },
  ]} />;
}
