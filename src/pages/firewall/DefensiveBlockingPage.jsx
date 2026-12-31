import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DefensiveBlockingPage({ refreshSignal }) {
  const [recs, setRecs] = useState([]);
  const [rules, setRules] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        setError('');
        const [r1, r2] = await Promise.all([
          apiFetch('/api/v1/firewall/recommendations?limit=100'),
          apiFetch('/api/v1/firewall/managed-rules?limit=100'),
        ]);
        if (active) {
          setRecs(r1.items || []);
          setRules(r2.items || []);
        }
      } catch (e) {
        if (active && e?.name !== 'AbortError') setError(e?.message || 'Failed to load defensive blocking data');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading defensive blocking centre…</div>;
  if (error) return <div className="p-4 rounded-xl border border-red-200 bg-red-50 text-xs text-red-700">{error}</div>;
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Defensive Blocking Centre</h1>
        <p className="text-xs text-slate-500">SIMULATION ONLY — physical-host firewall enforcement is disabled under SAFE_MODE=True.</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <div className="px-4 py-2.5 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">Recommendations ({recs.length})</div>
        <table className="w-full text-xs text-left">
          <tbody className="divide-y divide-slate-100">
            {recs.length === 0 ? <tr><td className="px-4 py-6 text-slate-500">No defensive recommendations proposed.</td></tr> : recs.map((r) => (
              <tr key={r.recommendation_id}><td className="px-3 py-2 font-mono">{r.recommendation_id}</td><td className="px-3 py-2">{r.rule_type}</td><td className="px-3 py-2 font-mono">{r.target_scope}</td><td className="px-3 py-2">{r.execution_environment}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <div className="px-4 py-2.5 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase">Managed Temporary Rules ({rules.length})</div>
        <table className="w-full text-xs text-left">
          <tbody className="divide-y divide-slate-100">
            {rules.length === 0 ? <tr><td className="px-4 py-6 text-slate-500">No TRINETRA-managed simulated rules active.</td></tr> : rules.map((m) => (
              <tr key={m.managed_rule_id}><td className="px-3 py-2 font-mono">{m.managed_rule_id}</td><td className="px-3 py-2">{m.state}</td><td className="px-3 py-2">{m.verification_outcome}</td><td className="px-3 py-2">{m.execution_environment}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
