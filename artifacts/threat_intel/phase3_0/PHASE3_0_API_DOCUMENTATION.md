# TRINETRA Phase 3.0: API Documentation

## Endpoints

### 1. `POST /api/v1/correlation/events`
Ingest network telemetry event, evaluate 6 security signals, aggregate evidence, and return threat assessment.
- **Request Body:** `CorrelationEventRequest` (target_ip, port, horizon_residuals, sentinel_detected, syn_ack_ratio, etc.)
- **Response:** `ThreatAssessmentResponse` (case_id, category, composite_threat_score, confidence, corroborating_signals, explanation, recommended_action).

### 2. `POST /api/v1/correlation/analyze`
On-demand multi-signal analysis of an endpoint observable.
- **Request Body:** `CorrelationAnalyzeRequest` (target_ip, observable)
- **Response:** `ThreatAssessmentResponse`

### 3. `GET /api/v1/correlation/cases`
List active threat correlation cases.
- **Query Params:** `limit` (default: 50)
- **Response:** `List[ThreatCaseResponse]`

### 4. `GET /api/v1/correlation/cases/{case_id}`
Retrieve details of a specific case by case ID.
- **Response:** `ThreatCaseResponse`

### 5. `GET /api/v1/correlation/signals`
List the 6 registered security signals and their capabilities.
- **Response:** `List[ThreatSignalRegistryItem]`

### 6. `GET /api/v1/correlation/health`
Retrieve correlation engine health, active cases, and IOC/asset counters.
- **Response:** `CorrelationHealthResponse`
