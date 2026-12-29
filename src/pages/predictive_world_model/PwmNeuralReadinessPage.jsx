import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function PwmNeuralReadinessPage({ refreshSignal }) {
  return <IdiDataView title="Neural Training Readiness" subtitle="Phase 9.9D mathematical estimates ONLY (NO neural training run)" endpoint="/api/v3/predictive-world-model/neural-readiness" refreshSignal={refreshSignal} columns={[{ key: 'architecture', label: 'Arch' }, { key: 'estimated_params', label: 'Params' }, { key: 'estimated_total_vram_mb', label: 'Est VRAM MB' }, { key: 'fits_rtx3050_6gb', label: 'Fits 6GB' }, { key: 'status', label: 'Status' }]} />;
}
