import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function PwmDatasetQualityPage({ refreshSignal }) {
  return <IdiDataView title="Dataset Quality Explorer" subtitle="Variance, constant dims, non-finite & missing-mask audit" endpoint="/api/v3/predictive-world-model/feature-quality" refreshSignal={refreshSignal} columns={[{ key: 'dataset_id', label: 'Dataset' }, { key: 'usable_non_constant_dims', label: 'Usable' }, { key: 'constant_dims_count', label: 'Const' }, { key: 'non_finite_count', label: 'Non-Finite' }, { key: 'observed_mask_fraction', label: 'Obs Frac' }]} />;
}
