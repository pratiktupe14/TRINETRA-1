import React, { useEffect } from 'react';
import { AlertCircle, CheckCircle2, Info, X, HelpCircle } from 'lucide-react';

export function Card({ children, className = '', padding = 'p-4' }) {
  return (
    <div
      className={`bg-white border border-slate-200 rounded-xl shadow-card ${padding} ${className}`}
    >
      {children}
    </div>
  );
}

export function CardHeader({ title, subtitle, action, icon: Icon }) {
  return (
    <div className="flex items-start justify-between gap-3 mb-3">
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          {Icon && <Icon size={16} className="text-blue-600 shrink-0" />}
          <h3 className="text-sm font-semibold text-slate-900 tracking-tight truncate">
            {title}
          </h3>
        </div>
        {subtitle && (
          <p className="text-xs text-slate-500 mt-0.5 leading-relaxed">{subtitle}</p>
        )}
      </div>
      {action && <div className="shrink-0 flex items-center gap-2">{action}</div>}
    </div>
  );
}

const TONE_CLASSES = {
  neutral: 'bg-slate-100 text-slate-700 border-slate-200',
  blue: 'bg-blue-50 text-blue-700 border-blue-200',
  emerald: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  amber: 'bg-amber-50 text-amber-800 border-amber-200',
  red: 'bg-red-50 text-red-700 border-red-200',
  indigo: 'bg-indigo-50 text-indigo-700 border-indigo-200',
};

export function Badge({ children, tone = 'neutral', className = '' }) {
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[11px] font-medium leading-4 whitespace-nowrap ${
        TONE_CLASSES[tone] || TONE_CLASSES.neutral
      } ${className}`}
    >
      {children}
    </span>
  );
}

export function SeverityBadge({ severity }) {
  const s = String(severity || 'INFO').toUpperCase();
  const tone =
    s === 'CRITICAL' || s === 'HIGH_CONFIDENCE_THREAT'
      ? 'red'
      : s === 'HIGH' || s === 'WARNING' || s === 'SUSPICIOUS'
      ? 'amber'
      : s === 'MEDIUM' || s === 'OBSERVATION'
      ? 'blue'
      : s === 'LOW' || s === 'NORMAL' || s === 'INFO'
      ? 'emerald'
      : 'neutral';
  return <Badge tone={tone}>{s}</Badge>;
}

export function StatusBadge({ status }) {
  const s = String(status || 'UNKNOWN').toUpperCase();
  const tone =
    ['RESOLVED', 'VERIFIED', 'APPROVED', 'ACTIVE', 'ONLINE', 'RUNNING', 'HEALTHY', 'COMPLETED', 'PASS', 'AVAILABLE'].some((k) =>
      s.includes(k)
    )
      ? 'emerald'
      : ['PENDING', 'INVESTIGATING', 'REMEDIATING', 'VERIFYING', 'PAUSED', 'HUMAN_REVIEW'].some((k) =>
          s.includes(k)
        )
      ? 'amber'
      : ['REJECTED', 'FAILED', 'ERROR', 'ESCALATED', 'OFFLINE', 'EXPIRED', 'BLOCKED', 'PROHIBITED'].some((k) =>
          s.includes(k)
        )
      ? 'red'
      : ['UNPROMOTED', 'ISOLATED', 'STOPPED', 'IDLE'].some((k) => s.includes(k))
      ? 'neutral'
      : 'blue';
  return <Badge tone={tone}>{s}</Badge>;
}

export function KpiCard({ label, value, subtext, icon: Icon, tone = 'blue', onClick }) {
  const iconColors = {
    blue: 'bg-blue-50 text-blue-600 border-blue-100',
    emerald: 'bg-emerald-50 text-emerald-600 border-emerald-100',
    amber: 'bg-amber-50 text-amber-600 border-amber-100',
    red: 'bg-red-50 text-red-600 border-red-100',
    slate: 'bg-slate-100 text-slate-600 border-slate-200',
  };
  const Wrapper = onClick ? 'button' : 'div';
  return (
    <Wrapper
      type={onClick ? 'button' : undefined}
      onClick={onClick}
      className={`text-left w-full bg-white border border-slate-200 rounded-xl p-4 shadow-card transition-all duration-150 ${
        onClick ? 'hover:border-blue-300 hover:shadow-elevated cursor-pointer focus:outline-none focus:ring-2 focus:ring-blue-500/30' : ''
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium text-slate-500">{label}</span>
        {Icon && (
          <div className={`p-1.5 rounded-lg border ${iconColors[tone] || iconColors.blue}`}>
            <Icon size={15} />
          </div>
        )}
      </div>
      <div className="mt-2 text-2xl font-semibold text-slate-900 tabular-nums tracking-tight">
        {value}
      </div>
      {subtext && <div className="mt-1 text-xs text-slate-500 truncate">{subtext}</div>}
    </Wrapper>
  );
}

export function Button({
  children,
  variant = 'primary',
  size = 'md',
  className = '',
  disabled = false,
  type = 'button',
  onClick,
  title,
  ariaLabel,
}) {
  const variants = {
    primary: 'bg-blue-600 text-white hover:bg-blue-700 border-transparent shadow-sm',
    secondary: 'bg-white text-slate-700 hover:bg-slate-50 border-slate-200 shadow-card',
    danger: 'bg-red-600 text-white hover:bg-red-700 border-transparent shadow-sm',
    success: 'bg-emerald-600 text-white hover:bg-emerald-700 border-transparent shadow-sm',
    ghost: 'bg-transparent text-slate-600 hover:bg-slate-100 border-transparent',
  };
  const sizes = {
    sm: 'px-2.5 py-1.5 text-xs',
    md: 'px-3.5 py-2 text-xs',
    lg: 'px-4 py-2.5 text-sm',
  };
  return (
    <button
      type={type}
      title={title}
      aria-label={ariaLabel}
      disabled={disabled}
      onClick={onClick}
      className={`inline-flex items-center justify-center gap-1.5 font-medium rounded-lg border transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-blue-500/30 disabled:opacity-50 disabled:cursor-not-allowed ${
        variants[variant] || variants.primary
      } ${sizes[size] || sizes.md} ${className}`}
    >
      {children}
    </button>
  );
}

export function EmptyState({ icon: Icon = Info, title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-10 px-6 border border-dashed border-slate-200 rounded-xl bg-slate-50/70">
      <div className="w-10 h-10 rounded-full bg-white border border-slate-200 flex items-center justify-center text-slate-400 mb-3 shadow-card">
        <Icon size={18} />
      </div>
      <h4 className="text-sm font-semibold text-slate-800">{title}</h4>
      {description && (
        <p className="text-xs text-slate-500 mt-1 max-w-md leading-relaxed">{description}</p>
      )}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorBanner({ error, onRetry, title = 'Backend Request Failed' }) {
  if (!error) return null;
  return (
    <div className="flex items-start justify-between gap-3 p-3.5 rounded-xl border border-red-200 bg-red-50 text-red-800 text-xs">
      <div className="flex items-start gap-2.5">
        <AlertCircle size={16} className="text-red-600 shrink-0 mt-0.5" />
        <div>
          <div className="font-semibold">{title}</div>
          <div className="mt-0.5 text-red-700">{typeof error === 'string' ? error : error.message}</div>
        </div>
      </div>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}

export function NoticeBanner({ tone = 'blue', title, children, icon: Icon = Info }) {
  const styles = {
    blue: 'border-blue-200 bg-blue-50/70 text-blue-900',
    amber: 'border-amber-200 bg-amber-50/80 text-amber-900',
    emerald: 'border-emerald-200 bg-emerald-50/80 text-emerald-900',
    slate: 'border-slate-200 bg-slate-100/80 text-slate-800',
  };
  const iconColor = {
    blue: 'text-blue-600',
    amber: 'text-amber-600',
    emerald: 'text-emerald-600',
    slate: 'text-slate-600',
  };
  return (
    <div className={`flex items-start gap-2.5 px-3.5 py-2.5 rounded-xl border text-xs ${styles[tone] || styles.blue}`}>
      <Icon size={15} className={`shrink-0 mt-0.5 ${iconColor[tone] || iconColor.blue}`} />
      <div className="min-w-0 leading-relaxed">
        {title && <span className="font-semibold mr-1.5">{title}:</span>}
        <span>{children}</span>
      </div>
    </div>
  );
}

export function SkeletonCard() {
  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 animate-pulse">
      <div className="h-3 w-24 bg-slate-200 rounded" />
      <div className="h-7 w-16 bg-slate-200 rounded mt-3" />
      <div className="h-2.5 w-32 bg-slate-100 rounded mt-2" />
    </div>
  );
}

export function SkeletonTable({ rows = 5 }) {
  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-3 animate-pulse">
      <div className="h-4 w-48 bg-slate-200 rounded" />
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-8 bg-slate-100 rounded" />
      ))}
    </div>
  );
}

export function Drawer({ open, onClose, title, subtitle, widthClass = 'max-w-2xl', children }) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label={title}>
      <div
        className="fixed inset-0 bg-slate-900/25 backdrop-blur-[1px] transition-opacity"
        onClick={onClose}
      />
      <div
        className={`relative z-10 w-full ${widthClass} bg-white h-full border-l border-slate-200 shadow-drawer flex flex-col`}
      >
        <div className="px-5 py-4 border-b border-slate-200 flex items-start justify-between gap-4">
          <div className="min-w-0">
            <h3 className="text-base font-semibold text-slate-900 truncate">{title}</h3>
            {subtitle && <p className="text-xs text-slate-500 mt-0.5 truncate">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close drawer"
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-500/30"
          >
            <X size={18} />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  );
}

export function ConfirmDialog({
  open,
  onClose,
  onConfirm,
  title,
  message,
  confirmLabel = 'Confirm',
  confirmVariant = 'primary',
  loading = false,
  children,
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={title}>
      <div className="fixed inset-0 bg-slate-900/30" onClick={onClose} />
      <div className="relative z-10 w-full max-w-md bg-white border border-slate-200 rounded-xl shadow-elevated p-5">
        <h3 className="text-base font-semibold text-slate-900">{title}</h3>
        {message && <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">{message}</p>}
        {children && <div className="mt-3">{children}</div>}
        <div className="mt-5 flex items-center justify-end gap-2">
          <Button variant="secondary" onClick={onClose} disabled={loading}>
            Cancel
          </Button>
          <Button variant={confirmVariant} onClick={onConfirm} disabled={loading}>
            {loading ? 'Processing...' : confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}

export function InfoTooltip({ text }) {
  return (
    <span className="group relative inline-flex items-center align-middle ml-1">
      <HelpCircle
        size={13}
        className="text-slate-400 hover:text-blue-600 cursor-help"
        tabIndex={0}
        aria-label={text}
      />
      <span className="pointer-events-none opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 transition-opacity duration-150 absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 w-56 p-2 rounded-lg bg-slate-900 text-white text-[11px] leading-snug shadow-lg z-40">
        {text}
      </span>
    </span>
  );
}

const EVIDENCE_TONES = {
  OBSERVED: 'blue',
  DERIVED: 'indigo',
  INFERRED: 'indigo',
  PREDICTED: 'indigo',
  SIMULATED: 'neutral',
  CONTROLLED_FIXTURE: 'emerald',
  HUMAN_REVIEWED: 'emerald',
  VERIFIED_FIXTURE: 'emerald',
  UNKNOWN: 'amber',
  UNAVAILABLE: 'red',
  RESEARCH_ONLY: 'amber',
};

export function EvidenceBadge({ evidence }) {
  const e = String(evidence || 'UNKNOWN').toUpperCase();
  return <Badge tone={EVIDENCE_TONES[e] || 'neutral'}>{e}</Badge>;
}

export function DataFreshnessIndicator({ source, updatedAt, className = '' }) {
  return (
    <span className={`inline-flex items-center gap-1.5 text-[11px] text-slate-500 font-mono ${className}`}>
      <span className="w-1.5 h-1.5 rounded-full bg-emerald-600" aria-hidden="true" />
      <span>{source || 'backend'}</span>
      {updatedAt && <span className="text-slate-400">· {updatedAt}</span>}
    </span>
  );
}

export function ResourceWarning({ title = 'Resource Constraint', message }) {
  if (!message) return null;
  return (
    <NoticeBanner tone="amber" title={title}>
      {message}
    </NoticeBanner>
  );
}

export function Tabs({ tabs, activeTab, onChange }) {
  return (
    <div className="flex items-center gap-1 border-b border-slate-200 overflow-x-auto" role="tablist">
      {tabs.map((tab) => {
        const isActive = tab.id === activeTab;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={isActive}
            onClick={() => onChange(tab.id)}
            className={`px-3.5 py-2 text-xs font-medium whitespace-nowrap border-b-2 transition-colors duration-150 focus:outline-none ${
              isActive
                ? 'border-blue-600 text-blue-700'
                : 'border-transparent text-slate-500 hover:text-slate-800 hover:border-slate-300'
            }`}
          >
            {tab.label}
            {tab.badge !== undefined && (
              <span
                className={`ml-1.5 px-1.5 py-0.2 rounded-full text-[10px] tabular-nums ${
                  isActive ? 'bg-blue-100 text-blue-700' : 'bg-slate-100 text-slate-600'
                }`}
              >
                {tab.badge}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
