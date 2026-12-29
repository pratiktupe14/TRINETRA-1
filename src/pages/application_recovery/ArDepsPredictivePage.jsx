import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ArDepsPredictivePage({ refreshSignal }) {
  const [deps, setDeps] = useState(null);
  const [pm, setPm] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [d, p] = await Promise.all([apiFetch('/api/v3/application-recovery/dependencies'), apiFetch('/api/v3/application-recovery/predictive-maintenance')]);
      setDeps(d); setPm(p);
    } catch (x) { setErr(x?.message || 'Failed to load dependencies & predictive maintenance.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Dependency Graph &amp; Predictive Maintenance</h1><p className="text-xs text-slate-500">Cycle/SPOF analysis • Statistical trend baselines only • Zero-padding into 280-D network World Model prohibited</p></div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1.5">
          <div className="font-semibold text-slate-700">Dependency Graph Summary</div>
          <div className="font-mono">nodes={deps?.node_count ?? 0} | healthy={String(deps?.healthy ?? false)}</div>
          <div className="font-mono">missing={JSON.stringify(deps?.missing_dependencies || [])}</div>
          <div className="font-mono">cycles={JSON.stringify(deps?.cycles || [])}</div>
          <div className="font-mono">spofs={JSON.stringify(deps?.single_points_of_failure || [])}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1.5">
          <div className="font-semibold text-slate-700">Predictive Maintenance Baseline</div>
          <div className="font-mono">status={pm?.status || '—'} | n={pm?.n_points ?? 0}</div>
          <div className="font-mono">persistence_mae={pm?.persistence_mae ?? '—'} | rolling_med={pm?.rolling_median_mae ?? '—'} | linear={pm?.linear_trend_mae ?? '—'}</div>
          <div className="font-mono text-amber-700">network_wm_compat={pm?.network_world_model_compat || '—'} | zero_pad={String(pm?.zero_padding_allowed ?? false)}</div>
        </div>
      </div>
    </div>
  );
}
