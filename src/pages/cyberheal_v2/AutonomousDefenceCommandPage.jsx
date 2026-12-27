import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function AutonomousDefenceCommandPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => { apiFetch('/api/v1/cyberheal-v2/overview').then(setData).catch((e) => setError(e?.message || 'Error')); }, [refreshSignal]);
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Autonomous Defence Command Centre</h1>
        <p className="text-xs text-slate-500">Unified CyberHeal v2 • SAFE_MODE=True • Level 4: {data?.level_4_production_status || 'DESIGN_ONLY_DISABLED'}</p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Capabilities</div><div className="text-xl font-semibold mt-1">{data?.capabilities_count ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Workflows</div><div className="text-xl font-semibold mt-1">{data?.workflows_count ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Learning Records</div><div className="text-xl font-semibold mt-1">{data?.learning_records_count ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Emergency Stop</div><div className={`text-sm font-semibold mt-2 ${data?.emergency_stop ? 'text-red-700' : 'text-emerald-700'}`}>{data?.emergency_stop ? 'ACTIVE' : 'CLEAR'}</div></div>
      </div>
    </div>
  );
}
