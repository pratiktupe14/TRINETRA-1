import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeOverviewPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      setData(await apiFetch('/api/v3/detection/overview'));
    } catch (e) { setError(e?.message || 'Failed to load detection engineering overview.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const rules = data?.rules || {};
  const cov = data?.coverage_summary || {};
  const rep = data?.latest_replay;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Detection Engineering Overview</h1>
          <p className="text-xs text-slate-500">Multi-format offline rules • pySigma + tomllib + yara-python • SAFE_MODE=True • HOST_DISABLED</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-emerald-200 bg-emerald-50 text-xs font-semibold text-emerald-700">
          {data?.sources_count ?? 0} Active Sources
        </span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Indexed Rules</div>
          <div className="text-2xl font-semibold mt-1">{(rules.total_rules ?? 0).toLocaleString()}</div>
          <div className="text-xs text-slate-500 mt-1">Sigma + Elastic + YARA</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">ATT&amp;CK Coverage (KG)</div>
          <div className="text-2xl font-semibold mt-1">{cov.coverage_percent ?? 0}%</div>
          <div className="text-xs text-slate-500 mt-1">{cov.techniques_matched_in_kg ?? 0} / {cov.kg_active_enterprise_techniques ?? 0} active</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Detection Alerts</div>
          <div className="text-2xl font-semibold mt-1">{(data?.alerts_total ?? 0).toLocaleString()}</div>
          <div className="text-xs text-slate-500 mt-1">Deduplicated offline replay</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">kill_process Suppressed</div>
          <div className="text-2xl font-semibold mt-1">{(rules.kill_process_actions_suppressed ?? 0).toLocaleString()}</div>
          <div className="text-xs text-slate-500 mt-1">ACTION_SUPPRESSED_SAFE_MODE</div>
        </div>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase mb-2">Engine Availability</div>
          <div className="space-y-1 text-xs">
            <div className="flex justify-between"><span>pySigma</span><span className="font-mono text-emerald-700">{data?.engines?.pySigma?.available ? `v${data.engines.pySigma.version}` : 'N/A'}</span></div>
            <div className="flex justify-between"><span>yara-python</span><span className="font-mono text-emerald-700">{data?.engines?.yara_python?.available ? `v${data.engines.yara_python.version}` : 'N/A'}</span></div>
            <div className="flex justify-between"><span>tomllib</span><span className="font-mono text-emerald-700">{data?.engines?.tomllib?.available ? data.engines.tomllib.version : 'N/A'}</span></div>
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase mb-2">Rules by Source</div>
          <div className="space-y-1 text-xs">
            {Object.entries(rules.by_source || {}).map(([k, v]) => (
              <div key={k} className="flex justify-between"><span className="text-slate-700">{k}</span><span className="font-semibold">{v.toLocaleString()}</span></div>
            ))}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase mb-2">Latest Offline Replay</div>
          {rep ? (
            <div className="space-y-1 text-xs">
              <div className="flex justify-between"><span>Run ID</span><span className="font-mono">{rep.run_id}</span></div>
              <div className="flex justify-between"><span>TP / FP / FN / TN</span><span className="font-semibold">{rep.true_positives} / {rep.false_positives} / {rep.false_negatives} / {rep.true_negatives}</span></div>
              <div className="flex justify-between"><span>YARA fixture hits</span><span className="font-semibold">{rep.yara_fixture_hits} / {rep.yara_fixtures_scanned}</span></div>
              <div className="flex justify-between"><span>Latency</span><span className="font-mono">{rep.latency_ms} ms</span></div>
            </div>
          ) : <div className="text-xs text-slate-400">No replay runs recorded yet.</div>}
        </div>
      </div>
    </div>
  );
}
