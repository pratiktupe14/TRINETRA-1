# Browser Request Failure Analysis

- Root cause of 2 transient `api_failures` in Phase 9.19 Playwright run 2: route-switch cancellation on the global shell poller during rapid navigation (run 1 reported `api_failures=0`, and all 7 `lab_*` pages populated live verified data).
- Fixed **DEF-03** in `src/utils/api.js`: added default `30s` `AbortController` timeout + clean external `AbortSignal` forwarding & timer cleanup.
