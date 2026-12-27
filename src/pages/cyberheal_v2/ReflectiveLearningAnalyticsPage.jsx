import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ReflectiveLearningAnalyticsPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  useEffect(() => { apiFetch('/api/v1/cyberheal-v2/learning').then((r) => setItems(r?.items || [])).catch(() => {}); }, [refreshSignal]);
  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold text-slate-900">Reflective Learning &amp; Recovery Analytics</h1>
      <p className="text-xs text-slate-500">Advisory learning records ({items.length}) • Never auto-modifies policies or model weights</p>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs text-slate-600">
        {items.length === 0 ? 'No reflective learning records captured yet.' : `${items.length} advisory outcome records available.`}
      </div>
    </div>
  );
}
