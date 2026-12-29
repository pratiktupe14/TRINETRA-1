import React from 'react';
import IdiDataView from '../../components/IdiDataView';

export default function PwmFeatureInspectorPage({ refreshSignal }) {
  return <IdiDataView title="280-D Feature Inspector" subtitle="Exact state_schema.py mapping (150+48+66+6+10=280)" endpoint="/api/v3/predictive-world-model/feature-contract" refreshSignal={refreshSignal} columns={[{ key: 'index', label: 'Idx' }, { key: 'name', label: 'Feature' }, { key: 'group', label: 'Group' }, { key: 'stat', label: 'Stat' }, { key: 'classification', label: 'Class' }]} />;
}
