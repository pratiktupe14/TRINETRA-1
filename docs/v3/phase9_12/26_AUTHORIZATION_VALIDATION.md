# Authorization Validation

`POST /validate-config`, `GET /export/{fmt}` enforce `HTTP 401`; `POST /execute-host` returns `HTTP 401` (unauth) / `HTTP 403 BLOCKED_BY_ENVIRONMENT` (auth).
