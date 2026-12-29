import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiRelationshipGraphPage({ refreshSignal }) {
  return <IdiDataView title="Identity Relationship Graph" subtitle="Private pseudonymized identity-to-device graph (isolated from public TI/KG)" endpoint="/api/v3/identity-intelligence/graph" itemsKey="edges" refreshSignal={refreshSignal} columns={[
    { key: 'src_node', label: 'Identity Node' }, { key: 'rel_type', label: 'Relationship' }, { key: 'dst_node', label: 'Device Node' },
    { key: 'source_namespace', label: 'Namespace' }, { key: 'observation_count', label: 'Observations' }, { key: 'confidence', label: 'Confidence' },
  ]} />;
}
