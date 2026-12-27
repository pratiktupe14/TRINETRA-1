import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function MultiAgentOrchestrationPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  useEffect(() => { apiFetch('/api/v1/cyberheal-v2/overview').then(setData).catch(() => {}); }, [refreshSignal]);
  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold text-slate-900">Multi-Agent Orchestration</h1>
      <p className="text-xs text-slate-500">15-stage bounded workflow reusing existing CyberHeal agents (no duplicates)</p>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap gap-2">
        {(data?.workflow_stages || []).map((s, i) => (
          <span key={s} className="px-2.5 py-1 rounded-lg bg-slate-50 border border-slate-200 text-xs font-mono text-slate-700">{i + 1}. {s}</span>
        ))}
      </div>
    </div>
  );
}
