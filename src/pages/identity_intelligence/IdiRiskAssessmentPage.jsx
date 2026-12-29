import React from 'react';
import IdiDataView from '../../components/IdiDataView';
export default function IdiRiskAssessmentPage({ refreshSignal }) {
  return <IdiDataView title="Identity Risk Assessment" subtitle="Explainable heuristic risk scores (NOT calibrated probabilities; account_mutation_authorized=false)" endpoint="/api/v3/identity-intelligence/risks" refreshSignal={refreshSignal} columns={[
    { key: 'identity_id', label: 'Identity ID' }, { key: 'risk_level', label: 'Risk' }, { key: 'confidence', label: 'Confidence' },
    { key: 'completeness', label: 'Completeness' }, { key: 'account_mutation_authorized', label: 'Auto-Action' }, { key: 'contributions', label: 'Factors' },
  ]} />;
}
