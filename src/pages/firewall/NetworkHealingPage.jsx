import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetworkHealingPage({ refreshSignal }) {
  const [verifs, setVerifs] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/firewall/verifications?limit=100');
        if (active) setVerifs(res.items || []);
      } catch (e) {
        if (active && e?.name !== 'AbortError') setError(e?.message || 'Failed to load network healing records');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading network healing workflows…</div>;
  if (error) return <div className="p-4 rounded-xl border border-red-200 bg-red-50 text-xs text-red-700">{error}</div>;
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Network Healing Centre</h1>
        <p className="text-xs text-slate-500">Simulated network healing verification &amp; escalation records (SAFE_MODE=True).</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
            <tr><th className="px-3 py-2">Verification ID</th><th className="px-3 py-2">Managed Rule</th><th className="px-3 py-2">Outcome</th><th className="px-3 py-2">Detail</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {verifs.length === 0 ? <tr><td colSpan={4} className="px-4 py-6 text-center text-slate-500">No network healing verifications recorded yet.</td></tr> : verifs.map((v) => (
              <tr key={v.verification_id}><td className="px-3 py-2 font-mono">{v.verification_id}</td><td className="px-3 py-2 font-mono">{v.managed_rule_id}</td><td className="px-3 py-2 font-semibold">{v.outcome}</td><td className="px-3 py-2 text-slate-600">{v.detail}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
