# API Reference — Paytm Business Twin AI

Interactive OpenAPI docs are available locally at `http://127.0.0.1:8000/docs` while running.
All mutating requests (`POST`, `PATCH`, `DELETE`) after login require the `bt_session` HttpOnly cookie, matching `Origin`, and `X-CSRF-Token` header.

## Core Endpoints
| Method & Path | Auth / Consent Scopes | Description |
|---|---|---|
| `GET /api/health` | Public | DB & trained ML artifact readiness |
| `POST /api/auth/login` | Public (rate-limited) | Argon2id verification, sets `bt_session` cookie & returns `csrf_token` |
| `GET /api/auth/session` | Session | Returns current user + `csrf_token` |
| `POST /api/auth/logout` | Session + CSRF | Revokes session in DB & clears cookie |
| `GET /api/privacy/notices` | Public | Versioned multilingual (`en`, `hi`, `kn`) DPDP notices |
| `GET /api/merchants` | Session | Lists merchants owned by authenticated user |
| `POST /api/merchants` | Session + CSRF | Creates merchant profile with all optional scopes `OFF` |
| `GET /api/merchants/{id}/consents` | Membership | Effective consent matrix + append-only history |
| `POST /api/merchants/{id}/consents/grant` | Membership + CSRF | Grants one unbundled scope (`sales_forecast`, etc.) |
| `POST /api/merchants/{id}/consents/revoke` | Membership + CSRF | Revokes scope, bumps `consent_version`, invalidates derived caches & running jobs |
| `GET /api/merchants/{id}/dashboard` | `sales_forecast` | KPIs, actual series, health indicators, optional scopes |
| `GET /api/merchants/{id}/twin` | `sales_forecast`, `expense_analysis` | Reconciled cash bridge, channel mix, editable assumptions |
| `GET /api/merchants/{id}/forecast?horizon=30&ai_enabled=true` | `sales_forecast` | Multi-step P10/P50/P90 forecast or AI-off ablation baseline |
| `GET /api/merchants/{id}/inventory` | `inventory_analysis` | SKU stock, 30d sell-through, reorder suggestions |
| `POST /api/merchants/{id}/simulate` | `sales_forecast`, `expense_analysis`, `inventory_analysis`, `debt_simulation` | Paired Monte Carlo simulation |
| `POST /api/merchants/{id}/compare` | Same 4 scopes | 5-option funding comparison + grid-search optimizer |
| `POST /api/merchants/{id}/stress-test` | Same 4 scopes | Adverse stress presets vs baseline & zero-loan |
| `GET/POST /api/merchants/{id}/scenarios` | `debt_simulation` (+3 on POST) | List or save named consent-tagged scenarios |
| `GET /api/merchants/{id}/mock-offers` | `debt_simulation` | Zero-network fictional NBFC terms + Mock KFS |
| `POST /api/merchants/{id}/partner-handoff/preview` | `debt_simulation` | Minimal fields preview for one simulated lender |
| `POST /api/merchants/{id}/partner-handoff/confirm` | `debt_simulation` + `partner_share` | Local synthetic handoff receipt (`external_network_calls: 0`) |
| `POST /api/merchants/{id}/import/preview` & `/commit` | Scope per `import_kind` | PII-checked CSV validation & atomic ledger commit |
| `GET /api/merchants/{id}/reports/{scenario_id}?format=pdf\|csv\|json` | `sales_forecast`, `expense_analysis`, `debt_simulation` | ReportLab PDF, formula-safe CSV, or JSON export |
| `POST /api/merchants/{id}/assistant` | Scoped per parsed intent | Deterministic EN/HI/KN assistant |
| `POST /api/merchants/{id}/privacy/export` & `DELETE /data` | Membership + CSRF | Own data export & confirmed raw/derived erasure |
