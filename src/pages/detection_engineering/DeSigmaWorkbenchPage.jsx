import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

const SAMPLE_SIGMA = `title: Demo Encoded PowerShell
id: 00000000-0000-0000-0000-000000000001
status: test
level: high
logsource:
  product: windows
  category: process_creation
detection:
  selection:
    CommandLine|contains: '-enc'
  condition: selection`;

export default function DeSigmaWorkbenchPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [rules, setRules] = useState([]);
  const [draft, setDraft] = useState(SAMPLE_SIGMA);
  const [valResult, setValResult] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [o, r] = await Promise.all([
        apiFetch('/api/v3/detection/overview'),
        apiFetch('/api/v3/detection/rules?source_id=sigma_hq&limit=15'),
      ]);
      setOv(o);
      setRules(r?.items || []);
    } catch (e) { setError(e?.message || 'Failed to load Sigma workbench.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const validate = async () => {
    setError('');
    try {
      setValResult(await apiFetch('/api/v3/detection/custom-rules/validate', {
        method: 'POST',
        body: JSON.stringify({ rule_format: 'SIGMA', title: 'Draft Sigma Rule', content: draft, save: false }),
      }));
    } catch (e) { setError(e?.message || 'Validation failed (local operator token required for POST).'); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">SigmaHQ Workbench (pySigma)</h1>
        <p className="text-xs text-slate-500">AST validation via pySigma {ov?.engines?.pySigma?.version || ''} • Extracted SigmaHQ corpus</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Sigma Rules Indexed</div><div className="text-xl font-semibold mt-1">{(ov?.rules?.by_source?.sigma_hq ?? 0).toLocaleString()}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">pySigma AST Validated</div><div className="text-xl font-semibold mt-1">{(ov?.rules?.by_compile_status?.PYSIGMA_VALIDATED ?? 0).toLocaleString()}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Deprecated Isolated</div><div className="text-xl font-semibold mt-1">{(ov?.rules?.deprecated_rules ?? 0).toLocaleString()}</div></div>
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <div className="flex justify-between items-center">
            <h2 className="text-xs font-semibold uppercase text-slate-600">Offline Sigma Draft Validator</h2>
            <button onClick={validate} className="px-3 py-1 rounded-lg bg-slate-900 text-white text-xs">Validate (pySigma)</button>
          </div>
          <textarea value={draft} onChange={(e) => setDraft(e.target.value)} rows={10} className="w-full border border-slate-300 rounded-lg p-2 font-mono text-[11px]" />
          {valResult && <div className={`p-2 rounded text-xs font-mono ${valResult.status === 'VALIDATED' ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'}`}>{JSON.stringify(valResult.validation)}</div>}
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <h2 className="text-xs font-semibold uppercase text-slate-600 mb-2">Sample SigmaHQ Rules</h2>
          <div className="space-y-1.5 text-xs max-h-64 overflow-y-auto">
            {rules.map((r) => (
              <div key={r.rule_uid} className="p-2 rounded border border-slate-100 flex justify-between gap-2">
                <span className="truncate font-medium text-slate-800">{r.title}</span>
                <span className="font-mono text-[10px] text-slate-500 shrink-0">{r.compile_status}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
