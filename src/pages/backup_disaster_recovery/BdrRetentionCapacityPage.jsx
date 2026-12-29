import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function BdrRetentionCapacityPage({ refreshSignal }) {
  const [ret, setRet] = useState(null);
  const [cap, setCap] = useState(null);
  const [bench, setBench] = useState([]);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [r, c, b] = await Promise.all([
        apiFetch('/api/v3/backup-recovery/retention-preview'),
        apiFetch('/api/v3/backup-recovery/capacity-forecast'),
        apiFetch('/api/v3/backup-recovery/benchmarks'),
      ]);
      setRet(r); setCap(c); setBench(b?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load retention/capacity data.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Retention, Capacity Forecasting &amp; Streaming Benchmarks</h1>
        <p className="text-xs text-slate-500">Simulate-before-apply retention protecting parent chains &amp; last good copy; statistical baselines refuse 280-D zero-padding</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid md:grid-cols-2 gap-3 text-xs">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1.5">
          <h2 className="font-semibold text-slate-800 uppercase">Retention Preview (Simulated Only)</h2>
          <div className="font-mono text-[11px] space-y-1">
            <div>Policy: {ret?.policy_id || '-'}</div>
            <div>Total backups: {ret?.total ?? 0}</div>
            <div>Keep protected: {ret?.keep_ids?.length ?? 0}</div>
            <div>Eligible to prune: {ret?.eligible_prune_ids?.length ?? 0}</div>
            <div>Last good protected: {String(Boolean(ret?.last_good_protected))}</div>
            <div>Parent chains protected: {String(Boolean(ret?.parent_chains_protected))}</div>
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1.5">
          <h2 className="font-semibold text-slate-800 uppercase">Capacity Forecast Baselines</h2>
          <div className="font-mono text-[11px] space-y-1">
            <div>Status: {cap?.status || '-'}</div>
            <div>World Model compat: {cap?.network_world_model_compat || 'INCOMPATIBLE_FEATURE_SPACE'}</div>
            <div>Persistence next: {cap?.persistence_next ?? 'N/A'}</div>
            <div>Moving avg next: {cap?.moving_avg_next ?? 'N/A'}</div>
            <div>Linear trend: {cap?.linear_trend_next ? cap.linear_trend_next.join(', ') : 'N/A'}</div>
          </div>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-700 mb-2 uppercase">Measured Streaming Benchmarks</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Size (MB)</th><th className="py-1 pr-2">Backup (ms)</th><th className="py-1 pr-2">Verify (ms)</th><th className="py-1 pr-2">Restore (ms)</th><th className="py-1 pr-2">RSS (MB)</th><th className="py-1 pr-2">Verified</th></tr></thead>
          <tbody>{bench.map((b) => (<tr key={b.size_mb} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-semibold">{b.size_mb}</td><td className="py-1.5 pr-2 font-mono">{b.backup_ms}</td><td className="py-1.5 pr-2 font-mono">{b.verify_ms}</td><td className="py-1.5 pr-2 font-mono">{b.restore_ms}</td><td className="py-1.5 pr-2 font-mono">{b.rss_mb}</td><td className="py-1.5 pr-2 font-mono">{String(b.verified)}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
