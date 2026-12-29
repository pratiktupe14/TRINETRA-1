import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiTemporalLabPage({ refreshSignal }) {
  return <IdiDataView title="Temporal Model Research Lab" subtitle="Ordered sequence architectures (LSTM, GRU, Causal TCN, Transformer)" endpoint="/api/v3/anomaly-intelligence/neural-catalog" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Model' }, { key: 'input_type', label: 'Input Type' }, { key: 'causal', label: 'Causal Masking' },
  ]} />;
}
