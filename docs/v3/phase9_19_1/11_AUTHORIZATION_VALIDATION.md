# Authentication & Authorization Validation

- `export_no_token`: expected `401`, actual `401` -> **PASS**
- `export_bad_token`: expected `401`, actual `401` -> **PASS**
- `host_exec_blocked`: expected `403`, actual `403` -> **PASS**
- `guest_exec_blocked`: expected `403`, actual `403` -> **PASS**
- `udt_host_blocked`: expected `403`, actual `403` -> **PASS**
- `prod_promo_blocked`: expected `403`, actual `403` -> **PASS**
- `binary_dl_blocked`: expected `403`, actual `403` -> **PASS**
- `cors_bad_origin_post`: expected `403`, actual `403` -> **PASS**
- `cors_bad_origin_get_no_acao`: expected `no_ACAO_header`, actual `no_ACAO_header` -> **PASS**