import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function LabBenchmarksTwinPage({ refreshSignal }) {
  const [benches, setBenches] = useState([]);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try { setBenches((await apiFetch('/api/v3/validation-lab/benchmarks')).items || []); }
    catch (x) { setErr(x?.message || 'Failed to load recovery benchmarks.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Recovery Benchmarks &amp; Digital Twin Comparison</h1>
        <p className="text-xs text-slate-500">LOCAL_FIXTURE measurements only (never represented as enterprise DR or guest VM times)</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse font-mono">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Scenario</th><th className="py-1 pr-2">Env</th><th className="py-1 pr-2">Repeats</th><th className="py-1 pr-2">Verified Rate</th><th className="py-1 pr-2">Exec p50 ms</th><th className="py-1 pr-2">Verify p50 ms</th><th className="py-1 pr-2">Total p50/p95 ms</th></tr></thead>
          <tbody>{benches.map((b) => (<tr key={b.scenario} className="border-b border-slate-100"><td className="py-1 pr-2 font-semibold">{b.scenario}</td><td className="py-1 pr-2">{b.environment}</td><td className="py-1 pr-2">{b.repeats}</td><td className="py-1 pr-2 text-emerald-700">{(b.verified_recovery_rate * 100).toFixed(0)}%</td><td className="py-1 pr-2">{b.exec_p50_ms}</td><td className="py-1 pr-2">{b.verify_p50_ms}</td><td className="py-1 pr-2">{b.total_p50_ms} / {b.total_p95_ms}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
