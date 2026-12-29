import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function AiiTrainingJobsPage({ refreshSignal }) {
  return (
    <IdiDataView
      title="AI Training Job Manager"
      subtitle="Real PyTorch CPU training jobs with atomic checkpoints & SHA-256 (RTX 3050 GPU gate returns HTTP 409 while C:<15GB or RAM<4GB)"
      endpoint="/api/v3/anomaly-intelligence/training/jobs?limit=100"
      refreshSignal={refreshSignal}
      columns={[
        { key: 'arch', label: 'Architecture' },
        { key: 'seed', label: 'Seed' },
        { key: 'device_used', label: 'Device' },
        { key: 'status', label: 'Status' },
        { key: 'epochs_completed', label: 'Epochs' },
        { key: 'best_val_loss', label: 'Best Val Loss' },
        { key: 'param_delta_l2', label: 'dW L2' },
        { key: 'duration_ms', label: 'Duration (ms)' },
      ]}
    />
  );
}
