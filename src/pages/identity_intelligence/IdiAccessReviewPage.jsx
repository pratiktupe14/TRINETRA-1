import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiAccessReviewPage({ refreshSignal }) {
  return <IdiDataView title="Access & Entitlement Review" subtitle="Periodic review cadence & least-privilege recommendations for human administrators" endpoint="/api/v3/identity-intelligence/access-reviews" refreshSignal={refreshSignal} columns={[
    { key: 'review_id', label: 'Review ID' }, { key: 'identity_id', label: 'Identity' }, { key: 'owner_ref', label: 'Owner Ref' },
    { key: 'review_status', label: 'Status' }, { key: 'expires_at', label: 'Expires' },
  ]} />;
}
