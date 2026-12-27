import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function FirewallOverviewPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        setData(await apiFetch('/api/v1/firewall/overview'));
      } catch (e) {
        setError(e?.message || 'Failed to load firewall overview');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading firewall overview…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Firewall Overview</h1>
        <p className="text-xs text-slate-500">Read-only Windows Firewall discovery &amp; governed simulation • SAFE_MODE=True • {data?.lab_status}</p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Baselines</div><div className="text-xl font-semibold text-slate-900 mt-1">{data?.baseline_count ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Drift Events</div><div className="text-xl font-semibold text-slate-900 mt-1">{data?.drift_count ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Recommendations</div><div className="text-xl font-semibold text-slate-900 mt-1">{data?.recommendations_count ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Managed Rules (Sim)</div><div className="text-xl font-semibold text-slate-900 mt-1">{data?.active_managed_rules ?? 0} / {data?.managed_rules_count ?? 0}</div></div>
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {(data?.providers || []).map((p) => (
          <div key={p.provider_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2 text-xs">
            <div className="font-semibold text-slate-900 text-sm">{p.provider_name}</div>
            <div className="flex justify-between"><span className="text-slate-500">Availability</span><span>{p.availability}</span></div>
            <div className="flex justify-between"><span className="text-slate-500">Write Enabled</span><span>{String(p.write_enabled)}</span></div>
            <div className="flex justify-between"><span className="text-slate-500">Profiles</span><span>{(p.profiles || []).map((pr) => `${pr.name}:${pr.enabled ? 'ON' : 'OFF'}`).join(', ') || 'NONE'}</span></div>
            <div className="text-[11px] text-slate-500 pt-1 border-t border-slate-100">{p.notes}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
