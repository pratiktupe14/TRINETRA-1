import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function AiiTrainingJobsPage({ refreshSignal }) {
  return <IdiDataView title="AI Training Job Manager" subtitle="Resource-gated training runs (HTTP 409 when GPU gate blocked)" endpoint="/api/v3/anomaly-intelligence/experiments" refreshSignal={refreshSignal} columns={[
    { key: 'code', label: 'Code' }, { key: 'name', label: 'Job / Experiment' }, { key: 'status', label: 'Status' }, { key: 'record_count', label: 'Records' },
  ]} />;
}
