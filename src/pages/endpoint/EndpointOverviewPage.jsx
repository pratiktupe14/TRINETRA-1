import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw, ShieldCheck, Activity, HardDrive, Cpu, AlertTriangle } from 'lucide-react';
import { apiFetch } from '../../utils/api';

function StatCard({ label, value, sub, icon: Icon, tone = 'slate' }) {
  const colors = {
    emerald: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    amber: 'bg-amber-50 text-amber-800 border-amber-200',
    red: 'bg-red-50 text-red-700 border-red-200',
    blue: 'bg-blue-50 text-blue-700 border-blue-200',
    slate: 'bg-slate-50 text-slate-700 border-slate-200',
  };
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs font-medium text-slate-500 uppercase tracking-wide">{label}</span>
        {Icon && (
          <span className={`p-1.5 rounded-lg border ${colors[tone] || colors.slate}`}>
            <Icon size={14} />
          </span>
        )}
      </div>
      <div className="text-xl font-semibold text-slate-900">{value ?? '—'}</div>
      {sub && <div className="text-xs text-slate-500 mt-1">{sub}</div>}
    </div>
  );
}

export default function EndpointOverviewPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      setError('');
      const res = await apiFetch('/api/v1/endpoint/overview');
      setData(res);
    } catch (e) {
      setError(e?.message || 'Failed to load endpoint overview');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshSignal]);

  if (loading) {
    return <div className="p-6 text-sm text-slate-500">Loading real-time endpoint telemetry…</div>;
  }
  if (error) {
    return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;
  }

  const res = data?.resources || {};
  const av = data?.antivirus_posture || {};
  const fw = data?.firewall_posture || {};
  const collectors = Object.entries(data?.collectors || {});

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Endpoint Overview</h1>
          <p className="text-xs text-slate-500">
            Authorized local read-only telemetry • SAFE_MODE=True • Freshness: {data?.telemetry_age_s ?? 0}s
            {data?.stale ? ' (STALE)' : ''}
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-white border border-slate-200 rounded-lg text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw size={13} /> Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <StatCard
          label="Registered Endpoints"
          value={data?.registered_devices_count ?? 0}
          sub={data?.monitoring_active ? 'Background polling active' : 'On-demand snapshot mode'}
          icon={ShieldCheck}
          tone="blue"
        />
        <StatCard
          label="Device Health"
          value={data?.health?.status || 'UNKNOWN'}
          sub={`${(data?.health?.findings || []).length} finding(s)`}
          icon={Activity}
          tone={data?.health?.status === 'HEALTHY' ? 'emerald' : 'amber'}
        />
        <StatCard
          label="CPU / RAM Usage"
          value={`${res.cpu_percent ?? '—'}% / ${res.ram_used_percent ?? '—'}%`}
          sub={`${res.ram_available_gb ?? '—'} GB free`}
          icon={Cpu}
          tone="slate"
        />
        <StatCard
          label="Storage Free (C: / D:)"
          value={`${res.disk_c_free_gb ?? '—'} / ${res.disk_d_free_gb ?? '—'} GB`}
          sub="Read-only capacity probe"
          icon={HardDrive}
          tone={typeof res.disk_c_free_gb === 'number' && res.disk_c_free_gb < 10 ? 'amber' : 'emerald'}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs font-semibold text-slate-500 uppercase mb-2">Security Posture</div>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-slate-600">Antivirus</span>
              <span className="font-medium text-slate-900">{av.posture || 'UNKNOWN'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-600">Firewall</span>
              <span className="font-medium text-slate-900">{fw.posture || 'UNKNOWN'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-600">Processes / Services</span>
              <span className="font-medium text-slate-900">{data?.process_count ?? 0} / {data?.service_count ?? 0}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-600">Active Connections</span>
              <span className="font-medium text-slate-900">{data?.connection_count ?? 0}</span>
            </div>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm lg:col-span-2">
          <div className="text-xs font-semibold text-slate-500 uppercase mb-2">Collector Health</div>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs">
            {collectors.map(([name, info]) => (
              <div key={name} className="p-2 rounded-lg border border-slate-200 bg-slate-50">
                <div className="font-medium text-slate-800 truncate">{name}</div>
                <div className="text-slate-500 mt-0.5">{info.status} • {info.duration_ms} ms</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {(data?.health?.findings || []).length > 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 text-xs text-amber-900 space-y-1">
          <div className="flex items-center gap-1.5 font-semibold"><AlertTriangle size={14} /> Health Observations</div>
          {data.health.findings.map((f, i) => <div key={i}>• {f}</div>)}
        </div>
      )}
    </div>
  );
}
