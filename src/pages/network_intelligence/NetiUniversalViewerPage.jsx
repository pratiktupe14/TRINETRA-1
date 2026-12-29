import React from 'react';
import UniversalDataViewer from '../../components/UniversalDataViewer';

export default function NetiUniversalViewerPage({ refreshSignal }) {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Universal Data Viewer & Safe Export</h1>
        <p className="text-xs text-slate-500">Filter, sort, inspect stats &amp; export redacted, formula-safe CSV / TSV / JSON / JSONL / Parquet / XLSX / HTML / TXT / PDF (ReportLab Unicode active)</p>
      </div>
      <UniversalDataViewer initialDataset="devices" refreshSignal={refreshSignal} />
    </div>
  );
}
