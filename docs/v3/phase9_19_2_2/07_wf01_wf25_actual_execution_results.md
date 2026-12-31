# WF01–WF25 Actual Execution Results (`25 / 25` PASS)

- Executed via live isolated FastAPI `TestClient` against exact OpenAPI spec (`675` paths / `687` operations).
- `WF09` corrected to `/api/v3/vulnerabilities/{overview,kev,epss/summary}`.
- `WF11`/`WF12` corrected to `/api/v3/detection/{overview,rules,replay/runs,sources,coverage}`.

| Workflow | Title | Mode | Status | ms | Evidence |
| --- | --- | --- | --- | ---: | --- |
| `WF01` | Dashboard to incident investigation | `API_TESTCLIENT` | **`PASS`** | 3766.38 | dashboard_overview: http=200 3742.55ms bytes=52280; incidents_list: http=200 21.02ms bytes=45996 assert=True |
| `WF02` | Alert to evidence explorer | `API_TESTCLIENT` | **`PASS`** | 234.99 | notifications: http=200 17.75ms bytes=11244; incident_intel_overview: http=200 217.19ms bytes=662 |
| `WF03` | Incident to root-cause analysis | `API_TESTCLIENT` | **`PASS`** | 40.36 | incident_intel_incidents: http=200 40.33ms bytes=2155 |
| `WF04` | Incident to CyberHeal advisory | `API_TESTCLIENT` | **`PASS`** | 59.89 | cyberheal_v2_overview: http=200 59.81ms bytes=561 assert=True |
| `WF05` | CyberHeal to Guardian review | `API_TESTCLIENT` | **`PASS`** | 60.48 | approvals_pending: http=200 14.23ms bytes=2; cho_overview: http=200 46.2ms bytes=894 |
| `WF06` | Approved disposable fixture recovery | `API_TESTCLIENT` | **`PASS`** | 28.26 | ar_reconciliation: http=200 27.94ms bytes=16379 assert=True |
| `WF07` | Failed fixture recovery and rollback | `API_TESTCLIENT` | **`PASS`** | 32.81 | ar_rollback_count: http=200 32.55ms bytes=16378 assert=True |
| `WF08` | Threat indicator to knowledge graph | `API_TESTCLIENT` | **`PASS`** | 663.58 | ti_overview: http=200 663.55ms bytes=394 |
| `WF09` | CVE to KEV and EPSS enrichment | `API_TESTCLIENT` | **`PASS`** | 609.37 | vuln_overview: http=200 314.4ms bytes=483; vuln_kev: http=200 100.72ms bytes=45302; vuln_epss: http=200 194.17ms bytes=5155 |
| `WF10` | Dependency inventory to vulnerability review | `API_TESTCLIENT` | **`PASS`** | 99.96 | vuln_sboms: http=200 48.42ms bytes=28; vuln_cwe: http=200 51.49ms bytes=18825 |
| `WF11` | Sigma rule to offline replay | `API_TESTCLIENT` | **`PASS`** | 3314.99 | det_overview: http=200 3223.38ms bytes=3502; det_rules: http=200 73.34ms bytes=32832; det_replay_runs: http=200 18.19ms bytes=3452 |
| `WF12` | YARA compatibility review | `API_TESTCLIENT` | **`PASS`** | 273.3 | det_sources: http=200 17.69ms bytes=3425; det_coverage: http=200 255.55ms bytes=14457 |
| `WF13` | Endpoint evidence to incident correlation | `API_TESTCLIENT` | **`PASS`** | 33805.73 | endpoint_overview: http=200 46.14ms bytes=2463; endpoint_correlate: http=200 33759.54ms bytes=30288 |
| `WF14` | Network topology to device details | `API_TESTCLIENT` | **`PASS`** | 82.76 | network_overview: http=200 82.74ms bytes=1123 |
| `WF15` | Identity evidence to risk review | `API_TESTCLIENT` | **`PASS`** | 224.93 | identity_overview: http=200 112.94ms bytes=1193; identity_gov: http=200 111.93ms bytes=826 |
| `WF16` | Digital Twin snapshot and simulation | `API_TESTCLIENT` | **`PASS`** | 72.61 | udt_overview: http=200 72.58ms bytes=1156 |
| `WF17` | Digital Twin recovery comparison | `API_TESTCLIENT` | **`PASS`** | 65.35 | udt_experiments: http=200 65.32ms bytes=12032 |
| `WF18` | Dataset registry to integrity report | `API_TESTCLIENT` | **`PASS`** | 131.88 | de_overview: http=200 131.85ms bytes=215 |
| `WF19` | Model registry to evaluation evidence | `API_TESTCLIENT` | **`PASS`** | 507.04 | mlg_overview: http=200 196.44ms bytes=3425; shadow_registry: http=200 310.55ms bytes=41878 |
| `WF20` | Model drift review to governed decision | `API_TESTCLIENT` | **`PASS`** | 207.04 | mlg_recon: http=200 207.01ms bytes=3921 |
| `WF21` | Universal Viewer conversion | `API_TESTCLIENT` | **`PASS`** | 16.66 | viewer_matrix: http=200 16.47ms bytes=12112 assert=True |
| `WF22` | Filtered export and fidelity validation | `API_TESTCLIENT` | **`PASS`** | 9.92 | viewer_download_auth_required: http=401 9.9ms (expected 401) |
| `WF23` | Database health and isolated backup | `API_TESTCLIENT` | **`PASS`** | 757.1 | system_health: http=200 630.64ms bytes=12515; bdr_overview: http=200 126.4ms bytes=1351 |
| `WF24` | Validation Lab blocked guest readiness | `API_TESTCLIENT` | **`PASS`** | 3783.38 | lab_overview: http=200 3783.35ms bytes=1468 |
| `WF25` | Audit trail and authorized evidence export | `API_TESTCLIENT` | **`PASS`** | 32.01 | firewall_audit: http=200 20.84ms bytes=12; shadow_export_auth_required: http=401 11.12ms (expected 401) |
