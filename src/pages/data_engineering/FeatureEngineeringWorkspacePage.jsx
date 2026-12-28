import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function FeatureEngineeringWorkspacePage({ refreshSignal }) {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const s = await apiFetch('/api/v3/data-engineering/statistics');
      setStats(s);
    } catch (e) {
      setError(e?.message || 'Failed to load feature engineering metadata.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const demo = stats?.epss_sample_scaler_demo;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Feature Engineering Workspace</h1>
        <p className="text-xs text-slate-500">Leakage-free chronological &amp; entity-grouped splitting • Train-only scaling • Model weights untouched</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1.5">
          <div className="text-xs font-semibold text-slate-900">Leakage Prevention Guarantees</div>
          <ul className="text-xs text-slate-600 list-disc pl-4 space-y-1">
            <li>Chronological split enforces strictly future-only validation and test slices.</li>
            <li>Entity-grouped split ensures zero host/user/entity overlap across train &amp; test.</li>
            <li>Z-score scaler fits mean and standard deviation exclusively on the training split.</li>
            <li>Domain A (280-D) and Domain B (65-D CTU-13) remain isolated from v3 schemas.</li>
          </ul>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <div className="text-xs font-semibold text-slate-900">Verified Train-Only Scaler Demo (EPSS 5k Sample)</div>
          {demo ? (
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="p-2 rounded bg-slate-50 border border-slate-100"><div className="text-[10px] text-slate-500">Train / Val / Test</div><div className="font-semibold text-slate-900">{demo.train_rows} / {demo.val_rows} / {demo.test_rows}</div></div>
              <div className="p-2 rounded bg-slate-50 border border-slate-100"><div className="text-[10px] text-slate-500">Train Mean</div><div className="font-mono font-semibold text-slate-900">{demo.mean}</div></div>
              <div className="p-2 rounded bg-slate-50 border border-slate-100"><div className="text-[10px] text-slate-500">Train Std</div><div className="font-mono font-semibold text-slate-900">{demo.std}</div></div>
              <div className="p-2 rounded bg-slate-50 border border-slate-100"><div className="text-[10px] text-slate-500">Model Training</div><div className="font-semibold text-amber-700">NOT RUN (Phase 9.0D)</div></div>
            </div>
          ) : (
            <div className="text-xs text-slate-500">No scaler demo record present in processed manifest yet.</div>
          )}
        </div>
      </div>
    </div>
  );
}
