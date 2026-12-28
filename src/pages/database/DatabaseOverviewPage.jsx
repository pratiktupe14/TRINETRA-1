import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch, formatBytes } from '../../utils/api';

function tone(s) {
  const v = String(s || '').toUpperCase();
  if (['HEALTHY', 'AVAILABLE', 'VERIFIED'].includes(v)) return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (['DEGRADED', 'UNCONFIGURED', 'PLANNED'].includes(v)) return 'bg-amber-50 text-amber-800 border-amber-200';
  return 'bg-slate-100 text-slate-600 border-slate-200';
}

export default function DatabaseOverviewPage({ refreshSignal }) {
  const [health, setHealth] = useState(null);
  const [stats, setStats] = useState(null);
  const [providers, setProviders] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [h, s, p] = await Promise.all([
        apiFetch('/api/v3/storage/health'),
        apiFetch('/api/v3/storage/statistics'),
        apiFetch('/api/v3/storage/providers'),
      ]);
      setHealth(h);
      setStats(s);
      setProviders(p?.items || []);
    } catch (e) {
      setError(e?.message || 'Failed to load database overview.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Database Overview</h1>
          <p className="text-xs text-slate-500">PostgreSQL (primary target) • SQLite (legacy/offline) • DuckDB (analytics) • Zero credentials exposed</p>
        </div>
        <span className={`px-2.5 py-1 rounded-full border text-xs font-semibold ${tone(health?.status)}`}>{health?.status || 'UNKNOWN'}</span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">PostgreSQL</div>
          <div className="text-sm font-semibold mt-1">{health?.postgresql?.status || 'UNKNOWN'}</div>
          <div className="text-xs text-slate-500 mt-1">{health?.postgresql?.detail || '—'}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Legacy SQLite (RO)</div>
          <div className="text-sm font-semibold mt-1">{health?.legacy_sqlite?.status || 'UNKNOWN'}</div>
          <div className="text-xs text-slate-500 mt-1">{stats?.legacy_incidents ?? 0} incidents • {formatBytes(stats?.legacy_size_bytes ?? 0)}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">DuckDB Analytics</div>
          <div className="text-sm font-semibold mt-1">{health?.duckdb?.status || 'UNKNOWN'}</div>
          <div className="text-xs text-slate-500 mt-1">Bounded memory &amp; thread limits</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">V3 ORM Tables</div>
          <div className="text-2xl font-semibold mt-1">{stats?.v3_orm_tables ?? 0}</div>
          <div className="text-xs text-slate-500 mt-1">Across 9 normalized domains</div>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Adapter</th><th className="py-2 px-3">Status</th><th className="py-2 px-3">Phase</th><th className="py-2 px-3">Notes</th></tr></thead>
          <tbody>
            {providers.map((p) => (
              <tr key={p.adapter} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-medium text-slate-900">{p.adapter}</td>
                <td className="py-2 px-3"><span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${tone(p.status)}`}>{p.status}</span></td>
                <td className="py-2 px-3 text-slate-600">{p.planned_phase}</td>
                <td className="py-2 px-3 text-slate-600">{p.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
