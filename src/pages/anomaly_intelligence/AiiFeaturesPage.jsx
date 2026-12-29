import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiFeaturesPage({ refreshSignal }) {
  return <IdiDataView title="Feature Engineering Studio" subtitle="Separate versioned contracts — legacy 280-D/78-D/18-D/31-D/65-D unaltered" endpoint="/api/v3/anomaly-intelligence/feature-contracts" refreshSignal={refreshSignal} columns={[
    { key: 'id', label: 'Contract ID' }, { key: 'domain', label: 'Domain' }, { key: 'dim', label: 'Dim' },
    { key: 'privacy', label: 'Privacy' }, { key: 'features', label: 'Features' },
  ]} />;
}
