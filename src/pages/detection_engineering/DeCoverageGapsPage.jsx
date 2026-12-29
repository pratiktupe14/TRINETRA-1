import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeCoverageGapsPage({ refreshSignal }) {
  const [cov, setCov] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      setCov(await apiFetch('/api/v3/detection/coverage'));
    } catch (e) { setError(e?.message || 'Failed to load coverage gaps.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">ATT&amp;CK Detection Coverage Gaps</h1>
        <p className="text-xs text-slate-500">Active Enterprise techniques with 0 SigmaHQ / Elastic TOML rules ({cov?.gaps_total ?? 0} total gaps)</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200">
            <tr><th className="p-3">Technique</th><th className="p-3">Name</th><th className="p-3">Type</th><th className="p-3">Priority</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(cov?.top_gaps || []).map((g) => (
              <tr key={g.technique_id} className="hover:bg-slate-50">
                <td className="p-3 font-mono font-semibold">{g.technique_id}</td>
                <td className="p-3">{g.name}</td>
                <td className="p-3 font-mono text-[11px]">{g.entity_type}</td>
                <td className="p-3"><span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${g.priority === 'P1_TECHNIQUE_GAP' ? 'bg-red-50 text-red-700 border border-red-200' : 'bg-amber-50 text-amber-700 border border-amber-200'}`}>{g.priority}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
