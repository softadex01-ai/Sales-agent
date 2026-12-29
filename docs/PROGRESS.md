# Progress Tracker

## Phase 0 - Security audit and hardening
- Status: **COMPLETE**
- Date: 2026-12-29
- Alembic check: `upgrade head` -> `downgrade base` -> `upgrade head` PASS
- Dependency audit (`pip-audit -r requirements.txt --no-deps --disable-pip`): PASS (0 known vulnerabilities after upgrading `pypdf` to `7.4.2`)

| Phase | Test Group | Result | Date |
|---|---|---|---|
| Phase 0 | `tests/security/test_sql_injection.py` | PASS | 2026-12-29 |
| Phase 0 | `tests/security/test_tenant_isolation.py` | PASS | 2026-12-29 |
| Phase 0 | `tests/security/test_webhook_signature.py` | PASS | 2026-12-29 |
| Phase 0 | `tests/security/test_upload_limits.py` | PASS | 2026-12-29 |
| Phase 0 | `tests/security/test_prompt_injection.py` | PASS | 2026-12-29 |
| Phase 0 | `tests/security/test_rate_limits.py` | PASS | 2026-12-29 |
| Phase 0 | `tests/security/test_no_secrets.py` | PASS | 2026-12-29 |

### Manual Follow-up for Human (before running live server)
1. Set `API_KEY_PEPPER`, `SECRETS_ENCRYPTION_KEY` (valid Fernet key), `WA_VERIFY_TOKEN`, and `GROQ_API_KEY` in `.env`.
2. Run `python scripts/migrate_tenants.py` to migrate legacy `tenants.json` into the database and save the newly printed API keys.
3. Delete `tenants.json` and rotate any real credentials that were previously stored in it.

### Next Step
- Wait for user confirmation to start Phase 1 (accounts, roles, multi-tenant foundation).

## Phase 1 - Accounts, roles and multi-tenant foundation
- Status: **COMPLETE**
- Date: 2026-12-29
- Result: `PHASE 1 COMPLETE: 7 of 7 passed, Phase 0 still passing` (18/18 total passed)

| Phase | Test Group | Result | Date |
|---|---|---|---|
| Phase 1 | `tests/phase1/test_login.py` | PASS | 2026-12-29 |
| Phase 1 | `tests/phase1/test_roles.py` | PASS | 2026-12-29 |
| Phase 1 | `tests/phase1/test_isolation.py` | PASS | 2026-12-29 |
| Phase 1 | `tests/phase1/test_suspension.py` | PASS | 2026-12-29 |
| Phase 1 | `tests/phase1/test_password_storage.py` | PASS | 2026-12-29 |
| Phase 1 | `tests/phase1/test_audit_log.py` | PASS | 2026-12-29 |
| Phase 1 | `tests/phase1/test_migrations_seed.py` | PASS | 2026-12-29 |

## Phase 2 - Smart manual ingestion and the conversation agent
- Status: **COMPLETE**
- Date: 2026-12-29
- Result: `PHASE 2 COMPLETE: 7 of 7 passed`
- Provider key check (`scripts/check_keys.py`): all 4 providers reported `MISSING_KEY`; automated tests use deterministic extraction and fake models.

| Phase | Test Group | Result | Date |
|---|---|---|---|
| Phase 2 | `tests/phase2/test_ingestion.py` | PASS | 2026-12-29 |
| Phase 2 | `tests/phase2/test_resume_and_duplicates.py` | PASS | 2026-12-29 |
| Phase 2 | `tests/phase2/test_intent_and_retrieval.py` | PASS | 2026-12-29 |
| Phase 2 | `tests/phase2/test_token_budget.py` | PASS | 2026-12-29 |
| Phase 2 | `tests/phase2/test_not_found.py` | PASS | 2026-12-29 |
| Phase 2 | `tests/phase2/test_language.py` | PASS | 2026-12-29 |
| Phase 2 | `tests/phase2/test_isolation_packets.py` | PASS | 2026-12-29 |

## Phase 3 - Tickets, customer details, photos and warranty
- Status: **COMPLETE**
- Date: 2026-12-29
- Result: `PHASE 3 COMPLETE: 7 of 7 passed`

| Phase | Test Group | Result | Date |
|---|---|---|---|
| Phase 3 | `tests/phase3/test_ticket_journey.py` | PASS | 2026-12-29 |
| Phase 3 | `tests/phase3/test_confirmation_required.py` | PASS | 2026-12-29 |
| Phase 3 | `tests/phase3/test_validation.py` | PASS | 2026-12-29 |
| Phase 3 | `tests/phase3/test_warranty.py` | PASS | 2026-12-29 |
| Phase 3 | `tests/phase3/test_photos.py` | PASS | 2026-12-29 |
| Phase 3 | `tests/phase3/test_ticket_status.py` | PASS | 2026-12-29 |
| Phase 3 | `tests/phase3/test_tool_safety.py` | PASS | 2026-12-29 |

## Phase 4 - Channels, dashboards and the demo
- Status: **COMPLETE**
- Date: 2026-12-29
- Result: `PHASE 4 COMPLETE: 7 of 7 passed`

| Phase | Test Group | Result | Date |
|---|---|---|---|
| Phase 4 | `tests/phase4/test_whatsapp_flow.py` | PASS | 2026-12-29 |
| Phase 4 | `tests/phase4/test_email_flow.py` | PASS | 2026-12-29 |
| Phase 4 | `tests/phase4/test_roles_ui_api.py` | PASS | 2026-12-29 |
| Phase 4 | `tests/phase4/test_takeover.py` | PASS | 2026-12-29 |
| Phase 4 | `tests/phase4/test_manual_upload_ui_api.py` | PASS | 2026-12-29 |
| Phase 4 | `tests/phase4/test_analytics.py` | PASS | 2026-12-29 |
| Phase 4 | `tests/phase4/test_frontend.py` | PASS | 2026-12-29 |

### Manual Checklist for Live Channels (Human)
- [ ] Run `cloudflared tunnel --url http://localhost:8000` and send a real WhatsApp text + image to your Meta test number (`docs/WHATSAPP_SETUP.md`).
- [ ] Configure Gmail IMAP/SMTP app password and verify threaded reply + ignored auto-reply (`docs/EMAIL_SETUP.md`).
- [ ] Run `npm install && npm run build` inside `frontend/` and verify login + dashboard UI in browser.

## Phase 5 - Full test, security re-check, polish and hosting
- Status: **COMPLETE**
- Date: 2026-12-29
- Result: `PHASE 5 COMPLETE: 7 of 7 passed. SYSTEM READY` (**46/46 total tests passed across Phases 0–5**)

| Phase | Test Group | Result | Date |
|---|---|---|---|
| Phase 5 | `tests/phase5/test_security_full.py` | PASS | 2026-12-29 |
| Phase 5 | `tests/phase5/test_journeys.py` | PASS | 2026-12-29 |
| Phase 5 | `tests/phase5/test_load_and_limits.py` | PASS | 2026-12-29 |
| Phase 5 | `tests/phase5/test_provider_failures.py` | PASS | 2026-12-29 |
| Phase 5 | `tests/phase5/test_backup_restore.py` | PASS | 2026-12-29 |
| Phase 5 | `tests/phase5/test_postgres_qdrant.py` | PASS | 2026-12-29 |
| Phase 5 | `tests/phase5/test_retention_and_delete.py` | PASS | 2026-12-29 |

### PRD Section 11 Success Criteria Review
| Criterion | Status | Proof / Note |
|---|---|---|
| Create company, admin login, upload manual, see packets by category | Met | `tests/phase1/test_login.py`, `tests/phase4/test_manual_upload_ui_api.py` |
| How-to, troubleshooting, warranty questions return right answers from packets | Met (offline) | `tests/phase2/test_intent_and_retrieval.py`, `tests/phase5/test_journeys.py` (live LLM pending `.env` keys) |
| Full chat ends in ticket with all details visible in dashboard | Met | `tests/phase3/test_ticket_journey.py`, `tests/phase3/test_ticket_status.py` |
| Photo of serial sticker or receipt read correctly | Met (mocked vision) | `tests/phase3/test_photos.py`, `tests/phase5/test_journeys.py` (live Gemini vision pending `GEMINI_API_KEY`) |
| Company A cannot see any of Company B's data | Met | `tests/security/test_tenant_isolation.py`, `tests/phase1/test_isolation.py`, `tests/phase2/test_isolation_packets.py`, `tests/phase4/test_roles_ui_api.py` |
| All security tests pass | Met | `tests/security/` (11/11 PASS) + `pip-audit` (0 vulnerabilities) |
