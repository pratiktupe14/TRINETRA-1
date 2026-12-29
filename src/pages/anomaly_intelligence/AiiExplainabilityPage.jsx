import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiExplainabilityPage({ refreshSignal }) {
  return <IdiDataView title="Explainable AI Explorer" subtitle="Per-feature PCA reconstruction attribution (correlation ≠ causation)" endpoint="/api/v3/anomaly-intelligence/advisories" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Model' }, { key: 'domain', label: 'Domain' }, { key: 'explanation', label: 'Attribution' },
  ]} />;
}
