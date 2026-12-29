import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiTimelinePage({ refreshSignal }) {
  return <IdiDataView title="Identity Evidence Timeline" subtitle="Chronological replay runs, window observations & audit milestones" endpoint="/api/v3/identity-intelligence/audit" refreshSignal={refreshSignal} columns={[
    { key: 'created_at', label: 'Timestamp' }, { key: 'action_type', label: 'Action' }, { key: 'actor', label: 'Actor' }, { key: 'summary', label: 'Summary' },
  ]} />;
}
