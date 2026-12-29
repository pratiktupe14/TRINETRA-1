import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';
export default function AiiHardwarePage({ refreshSignal }) {
  const [hw, setHw] = useState(null);
  const load = useCallback(async () => { try { setHw(await apiFetch('/api/v3/anomaly-intelligence/hardware')); } catch { setHw(null); } }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">AI Hardware & Resource Monitor</h1><p className="text-xs text-slate-500">Mandatory C: ≥15 GB &amp; RAM ≥4 GB gates protect RTX 3050 GPU training</p></div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
        {hw && Object.entries(hw).map(([k, v]) => <div key={k} className="p-2 rounded bg-slate-50 border border-slate-100"><div className="text-[10px] uppercase text-slate-500">{k}</div><div className="font-mono font-semibold mt-0.5">{Array.isArray(v) ? (v.join('; ') || 'None') : String(v)}</div></div>)}
      </div>
    </div>
  );
}
