# DEF-05 Polling & Cancellation Reconciliation

- Root cause: `syncGlobalState()` in `src/App.jsx` issued 5 overlapping `apiFetch()` calls without `AbortController` or in-flight guard.
- Fixed via `syncInFlightRef` deduplication + `syncAbortRef` unmount abort + ignoring expected `AbortError` + preserving `DEF-03` 30s timeout.
