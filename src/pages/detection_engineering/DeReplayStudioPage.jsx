import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeReplayStudioPage({ refreshSignal }) {
  const [runs, setRuns] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const r = await apiFetch('/api/v3/detection/replay/runs');
      setRuns(r?.items || []);
    } catch (e) { setError(e?.message || 'Failed to load replay runs.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const triggerReplay = async (dup) => {
    setBusy(true); setError('');
    try {
      await apiFetch('/api/v3/detection/replay/run', {
        method: 'POST',
        body: JSON.stringify({ max_sigma_rules: 120, include_duplicate_pass: dup }),
      });
      await load();
    } catch (e) { setError(e?.message || 'Replay requires local operator token.'); }
    finally { setBusy(false); }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Offline Detection Replay Studio</h1>
          <p className="text-xs text-slate-500">Harmless synthetic attack-chain &amp; benign control telemetry • TP/FP/FN/TN &amp; deduplication verification</p>
        </div>
        <div className="flex gap-2">
          <button disabled={busy} onClick={() => triggerReplay(false)} className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium disabled:opacity-50">Run Offline Replay</button>
          <button disabled={busy} onClick={() => triggerReplay(true)} className="px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-medium disabled:opacity-50">Test Deduplication</button>
        </div>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200">
            <tr><th className="p-3">Run ID / Mode</th><th className="p-3">Events / Rules</th><th className="p-3">Raw / New / Dedup</th><th className="p-3">TP / FP / FN / TN</th><th className="p-3">Precision / Recall</th><th className="p-3">YARA</th><th className="p-3">Latency</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {runs.map((r) => (
              <tr key={r.run_id} className="hover:bg-slate-50">
                <td className="p-3"><div className="font-mono font-semibold">{r.run_id}</div><div className="text-[10px] text-slate-400">{r.completed_at}</div></td>
                <td className="p-3">{r.events_evaluated} / {r.rules_evaluated}</td>
                <td className="p-3">{r.raw_matches} / {r.alerts_created} / {r.alerts_deduplicated}</td>
                <td className="p-3 font-mono">{r.true_positives} / {r.false_positives} / {r.false_negatives} / {r.true_negatives}</td>
                <td className="p-3 font-mono">{(r.details_json?.precision ?? 0).toFixed(2)} / {(r.details_json?.recall ?? 0).toFixed(2)}</td>
                <td className="p-3">{r.yara_fixture_hits}/{r.yara_fixtures_scanned}</td>
                <td className="p-3 font-mono">{r.latency_ms} ms</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
