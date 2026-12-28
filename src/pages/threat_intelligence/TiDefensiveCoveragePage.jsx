import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

function cTone(s) {
  if (s === 'OPERATIONALLY_VALIDATED') return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (s === 'FIXTURE_VALIDATED' || s === 'IMPLEMENTED') return 'bg-blue-50 text-blue-700 border-blue-200';
  if (s === 'UNAVAILABLE') return 'bg-slate-100 text-slate-600 border-slate-200';
  return 'bg-amber-50 text-amber-800 border-amber-200';
}

export default function TiDefensiveCoveragePage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setData(await apiFetch('/api/v3/threat-intelligence/defensive-coverage')); }
    catch (e) { setError(e?.message || 'Failed to load defensive coverage.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Defensive Coverage Dashboard</h1>
        <p className="text-xs text-slate-500">Strict separation: DOCUMENTED vs IMPLEMENTED vs FIXTURE_VALIDATED vs OPERATIONALLY_VALIDATED</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-900">{data?.note}</div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Control ID</th><th className="py-2 px-3">Name</th><th className="py-2 px-3">D3FEND Ref</th><th className="py-2 px-3">State</th><th className="py-2 px-3">Limitation</th></tr></thead>
          <tbody>
            {(data?.controls || []).map((c) => (
              <tr key={c.control_id} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-mono font-semibold">{c.control_id}</td>
                <td className="py-2 px-3 font-medium text-slate-900">{c.name}</td>
                <td className="py-2 px-3 font-mono text-slate-600">{c.d3fend_ref}</td>
                <td className="py-2 px-3"><span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${cTone(c.status)}`}>{c.status}</span></td>
                <td className="py-2 px-3 text-slate-600">{c.limitation}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
