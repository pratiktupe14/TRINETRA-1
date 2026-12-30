export const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';
export const WS_BASE = API_BASE.replace(/^http/, 'ws');

export async function apiFetch(path, options = {}) {
  const url = path.startsWith('http') ? path : `${API_BASE}${path}`;
  const headers = { ...(options.headers || {}) };
  try {
    const opToken = typeof window !== 'undefined' ? window.sessionStorage.getItem('trinetra_operator_token') : null;
    if (opToken && !headers['X-TRINETRA-Token'] && !headers['x-trinetra-token'] && !headers['Authorization']) {
      headers['X-TRINETRA-Token'] = opToken;
    }
  } catch {
    // ignore storage access issues
  }
  if (options.body && typeof options.body === 'string' && !headers['Content-Type'] && !headers['content-type']) {
    headers['Content-Type'] = 'application/json';
  }
  const timeoutMs = Number.isFinite(options.timeoutMs) ? options.timeoutMs : 30000;
  const controller = new AbortController();
  const externalSignal = options.signal;
  const onExternalAbort = () => controller.abort(externalSignal?.reason);
  if (externalSignal) {
    if (externalSignal.aborted) controller.abort(externalSignal.reason);
    else externalSignal.addEventListener('abort', onExternalAbort, { once: true });
  }
  const timer = setTimeout(() => controller.abort(new DOMException('Request timeout', 'TimeoutError')), timeoutMs);
  let res;
  try {
    res = await fetch(url, { ...options, headers, signal: controller.signal });
  } finally {
    clearTimeout(timer);
    if (externalSignal) externalSignal.removeEventListener('abort', onExternalAbort);
  }
  if (!res.ok) {
    if (res.status === 401 && typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent('trinetra:auth-required'));
    }
    let msg = `HTTP ${res.status}`;
    try {
      const errData = await res.json();
      msg = errData?.detail?.message || errData?.detail || errData?.message || msg;
    } catch {
      // ignore json parse error
    }
    const error = new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
    error.status = res.status;
    throw error;
  }
  return res.json();
}

export function formatTimestamp(ts) {
  if (!ts || ts <= 0) return 'N/A';
  const ms = ts > 1e12 ? ts : ts * 1000;
  try {
    return new Date(ms).toLocaleString(undefined, {
      year: 'numeric',
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    });
  } catch {
    return String(ts);
  }
}

export function formatRelativeTime(ts) {
  if (!ts || ts <= 0) return 'N/A';
  const sec = ts > 1e12 ? ts / 1000 : ts;
  const diff = Math.round(Date.now() / 1000 - sec);
  if (diff < 0) return `in ${Math.abs(diff)}s`;
  if (diff < 60) return `${diff}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

export function formatBytes(bytes) {
  const n = Number(bytes || 0);
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 * 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(2)} MB`;
  return `${(n / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

export function exportRowsToCsv(filename, rows) {
  if (!rows || rows.length === 0) return;
  const keys = Array.from(
    rows.reduce((set, row) => {
      Object.keys(row || {}).forEach((k) => set.add(k));
      return set;
    }, new Set())
  );
  const escapeCell = (val) => {
    let str = val === null || val === undefined ? '' : typeof val === 'object' ? JSON.stringify(val) : String(val);
    // Neutralize spreadsheet formula injection (DEF-02, Phase 9.19.1 audit)
    if (/^[=+\-@\t\r]/.test(str)) {
      str = `'${str}`;
    }
    if (str.includes(',') || str.includes('"') || str.includes('\n')) {
      return `"${str.replace(/"/g, '""')}"`;
    }
    return str;
  };
  const lines = [keys.join(','), ...rows.map((r) => keys.map((k) => escapeCell(r?.[k])).join(','))];
  const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
  triggerBlobDownload(filename, blob);
}

export function exportDataToJson(filename, data) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json;charset=utf-8;' });
  triggerBlobDownload(filename, blob);
}

export function triggerBlobDownload(filename, blob) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
