import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiCalibrationPage({ refreshSignal }) {
  return <IdiDataView title="Threshold Calibration Studio" subtitle="Validation-only percentile thresholds (final test set untouched)" endpoint="/api/v3/anomaly-intelligence/models" refreshSignal={refreshSignal} columns={[
    { key: 'model_id', label: 'Model' }, { key: 'split_hash', label: 'Split' }, { key: 'metrics', label: 'Threshold & Alert Rate' },
  ]} />;
}
