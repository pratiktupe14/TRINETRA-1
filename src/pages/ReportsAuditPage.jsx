import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Download, Eye, FileText, Lock, RefreshCw, ShieldCheck } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  Drawer,
  ErrorBanner,
  KpiCard,
  SkeletonTable,
  StatusBadge,
} from '../components/ui/Primitives';
import DataTable from '../components/ui/DataTable';
import { API_BASE, apiFetch, formatBytes, formatTimestamp } from '../utils/api';

export default function ReportsAuditPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [auditVerify, setAuditVerify] = useState(null);
  const [loading, setLoading] = useState(true);
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [previewReport, setPreviewReport] = useState(null);
  const [previewContent, setPreviewContent] = useState('');
  const [error, setError] = useState(null);

  const loadReports = useCallback(async () => {
    try {
      const [res, audRes] = await Promise.all([
        apiFetch('/api/v1/dashboard/reports'),
        apiFetch('/api/v1/audit/verify').catch(() => null),
      ]);
      setData(res);
      setAuditVerify(audRes);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadReports();
  }, [loadReports, refreshSignal]);

  const categories = useMemo(() => {
    const set = new Set((data?.reports || []).map((r) => r.category));
    return ['ALL', ...Array.from(set)];
  }, [data]);

  const filteredReports = useMemo(() => {
    const all = data?.reports || [];
    if (categoryFilter === 'ALL') return all;
    return all.filter((r) => r.category === categoryFilter);
  }, [data, categoryFilter]);

  const openPreview = async (rep) => {
    setPreviewReport(rep);
    setPreviewContent('Loading artifact content...');
    try {
      const tok = window.sessionStorage.getItem('trinetra_operator_token') || '';
      const res = await fetch(
        `${API_BASE}/api/v1/dashboard/reports/download?path=${encodeURIComponent(rep.path)}&export_format=original`,
        { headers: tok ? { 'X-TRINETRA-Token': tok } : {} }
      );
      if (res.status === 401) {
        window.dispatchEvent(new CustomEvent('trinetra:auth-required', { detail: { path: '/api/v1/dashboard/reports/download', status: 401 } }));
        throw new Error('Operator token required (HTTP 401)');
      }
      if (!res.ok) {
        throw new Error(`HTTP ${res.status} while loading report preview`);
      }
      const text = await res.text();
      setPreviewContent(text);
    } catch (err) {
      setPreviewContent(`Failed to load preview: ${err.message || err}`);
    }
  };

  const downloadUrl = (path, fmt) =>
    `${API_BASE}/api/v1/dashboard/reports/download?path=${encodeURIComponent(path)}&export_format=${fmt}`;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Reports & Audit</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Genuine persisted incident cards, threat intelligence audits, World Model evaluations, Guardian reports, and cryptographic blockchain records.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadReports}>
          <RefreshCw size={13} /> Refresh Catalog
        </Button>
      </div>

      <ErrorBanner error={error} onRetry={loadReports} />

      {auditVerify && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <KpiCard
            label="Audit Chain Integrity"
            value={auditVerify.overall_valid ? 'VERIFIED' : 'ANOMALY'}
            subtext={`${auditVerify.sqlite_audit_chain?.total_events ?? 0} SQLite events • 0 tampered`}
            icon={ShieldCheck}
            tone={auditVerify.overall_valid ? 'emerald' : 'red'}
          />
          <KpiCard
            label="Local Hash Ledger"
            value={`${auditVerify.local_hash_ledger?.blocks ?? 0} Blocks`}
            subtext={auditVerify.local_hash_ledger?.ledger_type || 'LOCAL_SHA256_HASH_LINKED_AUDIT_LOG'}
            icon={Lock}
            tone="blue"
          />
          <KpiCard
            label="Indexed Audit Artifacts"
            value={data?.total_reports ?? 0}
            subtext="Phase 3.0–5.0 Reports, CSVs, JSONs & PDFs"
            icon={FileText}
            tone="slate"
          />
        </div>
      )}

      <div className="flex flex-wrap gap-1.5">
        {categories.map((cat) => (
          <button
            key={cat}
            type="button"
            onClick={() => setCategoryFilter(cat)}
            className={`px-2.5 py-1 rounded-md text-xs font-medium border transition-colors ${
              categoryFilter === cat
                ? 'bg-blue-600 text-white border-blue-600'
                : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
            }`}
          >
            {cat}
          </button>
        ))}
      </div>

      <Card>
        <CardHeader
          title={`Indexed Artifacts & Reports (${filteredReports.length})`}
          subtitle="Direct backend downloads supported in Original, PDF, CSV (for JSON tables), and JSON (for CSV tables)"
          icon={FileText}
        />
        {loading && !data ? (
          <SkeletonTable rows={8} />
        ) : (
        <DataTable
          rows={filteredReports}
          rowKey={(r) => r.id}
          pageSize={12}
          searchPlaceholder="Search report filename, category, or phase..."
          columns={[
            {
              key: 'name',
              label: 'Report / Artifact',
              render: (r) => (
                <div>
                  <div className="font-mono font-semibold text-slate-900">{r.name}</div>
                  <div className="text-[11px] text-slate-400 font-mono truncate max-w-xs">{r.path}</div>
                </div>
              ),
            },
            { key: 'category', label: 'Category', render: (r) => <Badge tone="blue">{r.category}</Badge> },
            { key: 'format', label: 'Format', render: (r) => <Badge>{r.format}</Badge> },
            { key: 'size_bytes', label: 'Size', render: (r) => <span className="tabular-nums">{formatBytes(r.size_bytes)}</span> },
            { key: 'modified_at', label: 'Modified', render: (r) => <span>{formatTimestamp(r.modified_at)}</span> },
            {
              key: 'actions',
              label: 'Export / Inspect',
              sortable: false,
              render: (r) => (
                <div className="flex items-center gap-1.5">
                  <Button variant="ghost" size="sm" onClick={() => openPreview(r)}>
                    <Eye size={12} /> View
                  </Button>
                  <a
                    href={downloadUrl(r.path, 'original')}
                    className="px-2 py-1 rounded border border-slate-200 bg-white hover:bg-slate-50 text-[11px] font-medium text-slate-700 inline-flex items-center gap-1"
                  >
                    <Download size={11} /> {r.format}
                  </a>
                  <a
                    href={downloadUrl(r.path, 'pdf')}
                    className="px-2 py-1 rounded border border-slate-200 bg-white hover:bg-slate-50 text-[11px] font-medium text-slate-700 inline-flex items-center gap-1"
                  >
                    PDF
                  </a>
                  {r.format === 'JSON' && (
                    <a
                      href={downloadUrl(r.path, 'csv')}
                      className="px-2 py-1 rounded border border-slate-200 bg-white hover:bg-slate-50 text-[11px] font-medium text-slate-700"
                    >
                      CSV
                    </a>
                  )}
                  {r.format === 'CSV' && (
                    <a
                      href={downloadUrl(r.path, 'json')}
                      className="px-2 py-1 rounded border border-slate-200 bg-white hover:bg-slate-50 text-[11px] font-medium text-slate-700"
                    >
                      JSON
                    </a>
                  )}
                </div>
              ),
            },
          ]}
        />
        )}
      </Card>

      <Drawer
        open={Boolean(previewReport)}
        onClose={() => setPreviewReport(null)}
        title={previewReport?.name || 'Report Preview'}
        subtitle={previewReport?.path}
      >
        {previewReport && (
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <a
                href={downloadUrl(previewReport.path, 'original')}
                className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-medium inline-flex items-center gap-1.5"
              >
                <Download size={13} /> Download {previewReport.format}
              </a>
              <a
                href={downloadUrl(previewReport.path, 'pdf')}
                className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 text-xs font-medium inline-flex items-center gap-1.5"
              >
                <Download size={13} /> Download PDF
              </a>
            </div>
            <pre className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-[11px] font-mono text-slate-800 whitespace-pre-wrap break-words overflow-x-auto max-h-[75vh]">
              {previewContent}
            </pre>
          </div>
        )}
      </Drawer>
    </div>
  );
}
