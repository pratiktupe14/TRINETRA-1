import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function InciSourceHealthPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="Evidence Source Health"
      subtitle="Read-only domain bridge availability & integrity"
      endpoint="/api/v3/incident-intelligence/sources"
      refreshSignal={refreshSignal}
      columns={[{ key: 'domain', label: 'Domain' }, { key: 'source_path', label: 'Source' }, { key: 'status', label: 'Status' }, { key: 'record_or_table_hint', label: 'Records/Tables' }]}
    />
  );
}
