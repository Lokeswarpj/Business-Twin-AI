# Regulatory Matrix, Threat Model & Production Readiness — Paytm Business Twin AI

**Status:** Independent synthetic-data hackathon prototype (Team Melonwave). **NOT** RBI-approved, **NOT** a licensed bank/NBFC/LSP, and **NOT** certified compliant.  
**Last Verified:** 2026-12-15

## 1. Official Regulatory Basis (Checked 2026-12-15)

1. **Digital Personal Data Protection Act, 2023 & DPDP Rules, 2025**  
   - Official announcement: PIB Release ID `2190655` (`https://www.pib.gov.in/PressReleasePage.aspx?PRID=2190655&lang=2&reg=48`).  
   - Key obligations: Plain-language notice (SARAL), purpose limitation, data minimization, unbundled granular consent, easy withdrawal with immediate effect, data principal rights (access, correction, erasure, grievance redressal), breach notification, and phased compliance commencement (verify active commencement dates before deployment).
2. **RBI Digital Lending Directions, 2025 & NBFC Responsible Business Conduct Directions**  
   - Official sources: RBI Digital Lending Directions 2025 (`https://www.rbi.org.in/scripts/FS_Notification.aspx?Id=12848`, issued May 8, 2025) and RBI NBFC Responsible Business Conduct Master Directions (`https://www.rbi.org.in/Scripts/BS_ViewMasterDirections.aspx?id=12957` — verify any superseding entity-specific directions before production).  
   - Key obligations: Strict separation of Regulated Entity (RE: Bank/NBFC owning KYC, underwriting, KFS/APR, disbursement, servicing, grievance) vs LSP/DLA; direct borrower–RE fund flows; unbiased multi-lender presentation (zero dark patterns or commission bias); standardized Key Facts Statement (KFS) with true APR & cooling-off; prohibition on harvesting contacts, SMS, call logs, or broad media; India-based data storage and RE due diligence.
3. **Paytm Business Context**  
   - Official overview: `https://ir.paytm.com/our-business`. Paytm acts solely as a proposed distribution/LSP interface subject to contract and regulatory review; no actual Paytm partnership or license is claimed.

## 2. Regulatory Implementation Matrix

| Requirement | Source | Implementation Path | Test Evidence | Production Gap |
|---|---|---|---|---|
| Role separation (Merchant vs Twin vs LSP vs RE) | RBI DL Directions 2025 / NBFC RBC | `backend/app/services/lending_provider.py`, UI banners (`Layout.tsx`, `CreditPage.tsx`) | `test_mock_lender_makes_zero_outbound_network_calls` | Production needs executed RE-LSP agreements, CIMS DLA registration, and RE KYC/underwriting integration. |
| Working authentication & merchant isolation | DPDP Act / Security baseline | `backend/app/services/auth.py` (Argon2id, SHA-256 session tokens, HttpOnly/SameSite cookies, CSRF, Origin check, rate limiting), `policy.py` | `test_unauthenticated_and_cross_merchant_isolation`, `test_csrf_and_expired_and_logged_out_sessions` | Replace loopback HTTP dev exception with TLS/HTTPS (`COOKIE_SECURE=true`), IdP/OAuth2/OTP MFA, and centralized Redis rate limiter. |
| Multilingual standalone notice & unbundled OFF-by-default scopes | DPDP Act 2023 s.5-6 / Rules 2025 | `consent_notices` (`en`, `hi`, `kn` v1.0), `effective_consents` all initialized `0` in `seed.py` & `POST /api/merchants` | `test_consent_lifecycle_revocation_invalidation_and_inflight_job`, Playwright `01-consent-blocked.png` | Legal counsel sign-off on final vernacular notice text and Consent Manager interoperability where applicable. |
| Server-enforced consent & immediate revocation / derived invalidation | DPDP Act 2023 s.6(4)-(6) | `backend/app/services/policy.py` (`check_access`, `revoke_consent`, `invalidate_derived_data_for_scope`, `verify_and_complete_job`) | `test_consent_lifecycle_revocation_invalidation_and_inflight_job` | Distributed cache invalidation (e.g., Redis/job queue signals) and legal audit retention mapping. |
| Data minimization & PII/credential rejection | RBI DL Directions 2025 & DPDP s.4/s.6 | `backend/app/api/inventory_import.py` rejects PAN, Aadhaar, UPI PIN, phone, bank account headers/patterns; discards raw uploads | `test_csv_pii_rejection_duplicate_import_and_formula_sanitization` | Production Account Aggregator (AA) / consented Paytm settlement API integration with strict schema filters. |
| Encryption at rest & key separation | DPDP Rules 2025 security safeguards | `backend/app/services/crypto.py` (AES-256-GCM, unique 96-bit nonce + AAD, external key file) | Exercised in `seed.py`, `rights-requests`, `mock_handoffs`, `merchants` | SQLite DB itself is not full-DB encrypted (SQLCipher/encrypted RDS + KMS/HSM + India residency required in prod). |
| Data access, export, correction, erasure & grievance | DPDP Act 2023 s.11-13 | `backend/app/api/privacy.py` (`/privacy/export`, `PATCH /profile`, `DELETE /data`, `/rights-requests`) | `test_assistant_prompt_injection_deletion_and_audit_log_scrubbing` | Backup-purge SLAs, statutory tax/RBI ledger retention carve-outs, and DPBI escalation workflow. |
| Scrubbed audit trail (no secrets/financials) | DPDP & RBI audit trail | `backend/app/services/audit.py` (`FORBIDDEN_AUDIT_KEYS`, regex redaction) | `test_assistant_prompt_injection_deletion_and_audit_log_scrubbing` | Tamper-evident WORM/append-only SIEM log sink in production. |
| Mock KFS, dated-cash-flow APR, unbiased ranking, zero-loan option | RBI DL Directions 2025 KFS/APR & dark-pattern ban | `backend/app/finance/loans.py`, `optimizer.py`, `lending_provider.py` | `test_full_amortization_and_known_apr_calculation`, `test_optimizer_prefers_debt_free_and_abstains_when_infeasible` | Actual RE-generated KFS, cooling-off execution, and regulatory APR validation by partner RE. |
| Separate `partner_share` consent & zero outbound partner/AI calls | DPDP Act 2023 & local-first demo rule | `backend/app/services/lending_provider.py`, `assistant/engine.py` | `test_report_export_auth_and_partner_handoff_zero_network` | Mutual-TLS signed partner payload exchange only after explicit borrower-directed RE handoff. |

## 3. Threat Model (STRIDE Summary)

| Threat | Mitigation in Prototype | Residual / Production Gap |
|---|---|---|
| **Spoofing / Session Hijack** | Argon2id hashes, 32-byte random tokens stored as SHA-256 hashes, HttpOnly/SameSite cookies, expiry & logout revocation | Loopback HTTP dev mode lacks TLS (`COOKIE_SECURE=false` in dev). |
| **CSRF / Cross-Origin Mutation** | Double-checked `X-CSRF-Token` header + strict `Origin`/`Referer` allowlist on mutations | Enforce strict HTTPS + HSTS + CSP in production. |
| **IDOR / Cross-Merchant Leakage** | `require_merchant_membership` on every nested `/merchants/{id}/*` route, export, report, and assistant call | Add automated fuzzing/pentest prior to multi-tenant hosting. |
| **Consent Bypass via Cached Forecasts/Jobs** | `consent_version` + `invalidated_at` checked on reads; `verify_and_complete_job` rechecks before publication | Add async queue cancellation hooks if long-running background workers are introduced. |
| **CSV Formula Injection & PII Exfiltration** | `sanitize_csv_cell` prefixes `=,+,-,@`; upload parser rejects PII columns/patterns & discards raw bytes | Add malware/antivirus scanning on production uploads. |
| **Prompt Injection on Assistant** | Deterministic regex intent parser + `_INJECTION_RE` blocklist; zero LLM calls, zero raw prompt logging | If an LLM is ever added post-hackathon, enforce strict JSON schema tool sandboxing. |

## 4. Incident Response & Breach Assessment Workflow (Documentation Only)
1. **Detection & Containment:** Monitor `audit_events` for repeated `auth_login_failed`, `consent_scope_denied`, or `merchant_access_denied` spikes; immediately revoke active `sessions` and rotate external AES-GCM keys.
2. **Assessment:** Identify affected `merchant_id`s, data categories, and whether encrypted vs unencrypted SQLite tables were exposed.
3. **Notification (Production Requirement):** Under DPDP Act 2023 s.8(6) and DPDP Rules 2025, notify the Data Protection Board of India and affected principals within prescribed timelines, plus notify any partner RE under RBI reporting timelines. *(No automated regulator submission exists in this prototype.)*

## 5. Production Readiness Checklist
- [ ] Replace SQLite with encrypted PostgreSQL (India region) + KMS-managed key rotation.
- [ ] Enable HTTPS/TLS (`COOKIE_SECURE=true`), MFA/OTP auth, and production secret manager.
- [ ] Execute RE-LSP agreements, CIMS DLA listing, and Account Aggregator (AA) integration.
- [ ] Conduct independent CERT-In / VAPT security audit and DPDP legal review.
