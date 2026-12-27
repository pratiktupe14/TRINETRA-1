import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function CrossDomainIncidentIntelPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  useEffect(() => { apiFetch('/api/v1/cyberheal-v2/incidents').then((r) => setItems(r?.items || [])).catch(() => {}); }, [refreshSignal]);
  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold text-slate-900">Cross-Domain Incident Intelligence</h1>
      <p className="text-xs text-slate-500">Unified v2.0 incident envelopes ({items.length}) • Inferred relationships separated from confirmed compromise</p>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs text-slate-600">
        {items.length === 0 ? 'No unified cross-domain incidents submitted yet.' : `${items.length} unified incidents recorded.`}
      </div>
    </div>
  );
}
