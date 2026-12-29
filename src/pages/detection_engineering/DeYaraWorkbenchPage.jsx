import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeYaraWorkbenchPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [scanRes, setScanRes] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      setOv(await apiFetch('/api/v3/detection/overview'));
    } catch (e) { setError(e?.message || 'Failed to load YARA workbench.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const runFixture = async () => {
    setError('');
    try {
      setScanRes(await apiFetch('/api/v3/detection/yara/fixture-test', { method: 'POST' }));
    } catch (e) { setError(e?.message || 'Fixture test requires local operator token.'); }
  };

  const cs = ov?.rules?.by_compile_status || {};
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">YARA Workbench (yara-python)</h1>
          <p className="text-xs text-slate-500">In-memory compile &amp; synthetic marker fixture scan only • ZERO host filesystem scanning</p>
        </div>
        <button onClick={runFixture} className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium">Run Synthetic Fixture Scan</button>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Elastic YARA Files</div><div className="text-xl font-semibold mt-1">{(ov?.rules?.by_source?.elastic_protection_yara ?? 0).toLocaleString()}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Community YARA Files</div><div className="text-xl font-semibold mt-1">{(ov?.rules?.by_source?.yara_community ?? 0).toLocaleString()}</div></div>
        <div className="bg-emerald-50 rounded-xl border border-emerald-200 p-4 shadow-sm"><div className="text-[11px] text-emerald-700 uppercase">Compiled OK</div><div className="text-xl font-semibold text-emerald-900 mt-1">{(cs.YARA_COMPILED_OK ?? 0).toLocaleString()}</div></div>
        <div className="bg-amber-50 rounded-xl border border-amber-200 p-4 shadow-sm"><div className="text-[11px] text-amber-700 uppercase">Skipped (Unsup. Mod)</div><div className="text-xl font-semibold text-amber-900 mt-1">{(cs.SKIPPED_UNSUPPORTED_MODULE ?? 0).toLocaleString()}</div></div>
      </div>
      {scanRes && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <div className="text-xs font-semibold">Synthetic In-Memory Scan: {scanRes.fixture_hits}/{scanRes.fixtures_scanned} hits · Accuracy {(scanRes.accuracy * 100).toFixed(1)}%</div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
            {(scanRes.results || []).map((r) => (
              <div key={r.fixture_id} className="p-2 rounded border border-slate-200 flex justify-between">
                <span className="font-mono">{r.fixture_id}</span>
                <span className={r.correct ? 'text-emerald-700 font-semibold' : 'text-red-700 font-semibold'}>{r.matched_rules.join(', ') || 'CLEAN'}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
