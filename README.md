# Support Agent SaaS

A multi-tenant AI customer support platform for home-appliance, electronics, and product companies. Companies upload their product manuals once; the platform splits each manual into categorized topic packets and indexes them in Qdrant. Customers chat naturally over **WhatsApp** or **Email** in **English, Urdu, or Roman Urdu**—receiving grounded answers, step-by-step troubleshooting, photo-based serial/receipt reading, automated warranty checks, and confirmed service/warranty tickets—while staff monitor and take over conversations from a clean, accessible web dashboard.

> **Repository:** `https://github.com/softadex01-ai/Sales-agent` (branch: `master`)  
> **Single Source of Truth:** [`docs/PRD.md`](docs/PRD.md) · **Phase Plan:** [`docs/PHASES.md`](docs/PHASES.md) · **Progress:** [`docs/PROGRESS.md`](docs/PROGRESS.md)

---

## Table of Contents

1. [System Architecture](#system-architecture)
2. [End-to-End Product Flows](#end-to-end-product-flows)
3. [Implementation Phases & Verification](#implementation-phases--verification)
4. [Security Architecture (Phase 0)](#security-architecture-phase-0)
5. [UI & HCI Design System (Stitch)](#ui--hci-design-system-stitch)
6. [Project Structure](#project-structure)
7. [API Overview](#api-overview)
8. [Setup Instructions](#setup-instructions)
9. [Environment Variables](#environment-variables)
10. [Running Tests](#running-tests)
11. [Live Deployment Checklist](#live-deployment-checklist)
12. [Documentation Index](#documentation-index)

---

## System Architecture

```mermaid
flowchart LR
    subgraph Channels["Customer Channels"]
        WA["WhatsApp Cloud API\n(Signed Webhook)"]
        EM["Email\n(IMAP Poll / SMTP Reply)"]
        API["REST / Widget API"]
    end

    subgraph Backend["FastAPI Backend (Multi-Tenant)"]
        MW["Security & Limits Middleware\n(Headers · Body Cap · IP Limit)"]
        AUTH["Auth & RBAC\n(Argon2 · JWT · Rotating Refresh)"]
        SCOPE["Tenant Scope Layer\n(company_id enforced server-side)"]
        PIPE["Agent Pipeline\n(Intent -> Product -> RAG -> Guard)"]
        TOOLS["Fixed Tool Registry\n(Validated Pydantic Args)"]
        INGEST["Manual Ingestion Worker\n(PDF/TXT/DOCX -> Topic Packets)"]
        PHOTO["Photo Vision Flow\n(Serial / Error Code / Receipt)"]
    end

    subgraph Providers["LLM & Vision Providers (app/llm.py)"]
        GROQ["Groq (Primary Chat)"]
        CEREB["Cerebras (Backup Chat)"]
        GEM["Gemini (Manuals & Photos)"]
        OR["OpenRouter (Last Fallback)"]
    end

    subgraph Storage["Data & Vector Stores"]
        DB["SQLite (Demo) / PostgreSQL (Prod)\nSQLAlchemy 2 + Alembic"]
        QD["Qdrant Vector Store\nfastembed (384-dim bge-small-en-v1.5)"]
    end

    subgraph Web["React + Vite + TypeScript UI"]
        DASH["Company Dashboard\n(Analytics · Chat · Tickets · Manuals)"]
        ADMIN["Super Admin Panel\n(Companies · Plans · Usage)"]
    end

    WA --> MW
    EM --> MW
    API --> MW
    MW --> AUTH --> SCOPE --> PIPE
    PIPE --> TOOLS
    PIPE --> QD
    PIPE --> DB
    PIPE --> Providers
    INGEST --> GEM
    INGEST --> QD
    INGEST --> DB
    PHOTO --> GEM
    Web --> AUTH
```

---

## End-to-End Product Flows

### 1. Manual Ingestion (RAG with Topic Packets)
```mermaid
flowchart TD
    A["Company Admin uploads PDF / TXT / DOCX\n(<= 20 MB, <= 300 PDF pages)"] --> B["Extension + Magic-Byte Check\nRandom filename outside web root"]
    B --> C["Job queued in DB\n(status: queued)"]
    C --> D["Page-by-page extraction\n(< 30 chars = scanned -> Gemini Vision)"]
    D --> E["Windowed LLM chunking (3-5 pages, 1-page overlap)"]
    E --> F["Structured JSON Packets\n(title, category, symptom, text, page_range)"]
    F --> G["Deduplicate + Embed via fastembed\nStore in DB + Qdrant with company_id"]
    G --> H["Admin reviews / edits / deletes / reprocesses packets"]
```

Allowed packet categories: `warranty`, `returns`, `service_and_repair`, `troubleshooting`, `installation`, `usage_and_features`, `safety`, `specifications`, `contact_and_service_centres`, `other`.

### 2. Conversation Agent & Escalation Pipeline
1. **Customer lookup:** Scoped by `(company_id, channel, external_id)`.
2. **Intent classification:** Fast keyword rules with LLM fallback (`how_to_use`, `installation`, `troubleshooting`, `warranty_claim`, `service_request`, `return`, `complaint`, `other`) plus language detection (English / Urdu / Roman Urdu).
3. **Product selection:** Uses single company product, customer's saved product, message hint, or asks one short question.
4. **Scoped retrieval:** Searches Qdrant with mandatory `company_id`, `product_id`, and intent-mapped categories (top 4 packets, single fallback without category filter).
5. **Grounded reply:** Responds concisely in the customer's language from `<knowledge>` packets only. Prompt stays under configured token budget.
6. **Guard & escalation:** Validates JSON schema, checks for leaked prompts/secrets, and escalates on angry sentiment, legal keywords, refund demands, repeated failures, or missing manual info.

### 3. Ticket Creation & Warranty Check Flow
1. **Trigger:** Customer asks for a technician/warranty/replacement or agrees after troubleshooting fails.
2. **Warranty check:** Looks up serial in uploaded `sales_records` CSV (`in_warranty` / `out_of_warranty` / `unknown`). If unknown, requests a receipt photo (`receipt_photo`, flagged for human verification).
3. **Detail collection (one question at a time):** Full name, validated phone, optional email, address + city, product/model, serial, purchase date, problem description.
4. **Explicit confirmation:** Reads back summary; server refuses `create_ticket` until customer gives a clear yes.
5. **Lifecycle:** `open` → `assigned` → `technician_scheduled` → `in_progress` → `resolved` → `closed` (or `cancelled`). Every transition records a `ticket_events` row and notifies the customer.

### 4. Human Take-Over
Staff can toggle any conversation between `agent` and `human` mode. When taken over, the AI stops replying and staff replies are sent out over the original channel (WhatsApp or Email) until handed back.

---

## Implementation Phases & Verification

All phases are implemented and verified with **46 passing automated tests** (offline/mocked providers for deterministic CI; live API tests run via `scripts/eval_live.py` once `.env` keys are added).

| Phase | Scope | Commit | Tests |
|---|---|---|---|
| **Phase 0** | Security audit, hashed API keys, Fernet secrets, SQLAlchemy 2 + Alembic, strict validation, upload checks, rate limits, token budget, prompt-injection defense, log redaction, pinned deps | `375fadc` | 7/7 groups PASS |
| **Phase 1** | Multi-tenant accounts, `super_admin` / `company_admin` / `team_member` RBAC, Argon2 passwords, JWT + rotating refresh tokens, lockout, suspension, audit logs, Docker setup | `03c938b` | 7/7 groups PASS |
| **Phase 2** | Products API, background manual ingestion with resume/dedup, topic packets, packet review API, RAG agent pipeline, language matching | `f5fc460` | 7/7 groups PASS |
| **Phase 3** | Customer products, sales CSV warranty check, photo understanding flow, fixed tool registry, ticket state machine with confirmation, status transitions & events | `26b5c80` | 7/7 groups PASS |
| **Phase 4** | Channel adapter interface, WhatsApp webhook & 24h window guard, Email IMAP/SMTP threader, human take-over, analytics API, React/Vite/TS frontend, demo seed | `b703335` | 7/7 groups PASS |
| **Phase 5** | Full security re-check, 5 end-to-end journeys, concurrent load test, provider failure fallbacks, backup/restore scripts, `/health` & `/ready`, retention & delete-customer, prod Compose | `a2516a8` | 7/7 groups PASS |
| **UI Upgrade** | Stitch-designed HCI dashboard, WCAG AA contrast, 44px touch targets, semantic status chips, responsive drawer, RTL Urdu chat view | `a3a16f0` | `test_frontend.py` PASS |

> **Note:** Live LLM/vision accuracy and real WhatsApp/Email round-trips require your provider keys in `.env` and Meta/Gmail credentials. See [Live Deployment Checklist](#live-deployment-checklist).

---

## Security Architecture (Phase 0)

Full audit log: [`docs/SECURITY_AUDIT.md`](docs/SECURITY_AUDIT.md).

- **Tenant Isolation:** Every DB query passes through `app/tenant_scope.py` and takes `company_id` exclusively from the verified server-side token or API key. Every Qdrant vector search requires a non-empty `tenant_id` filter.
- **Secrets at Rest:** Company API keys are hashed with SHA-256 + `API_KEY_PEPPER` (compared via `hmac.compare_digest`). Channel secrets (WhatsApp token/app secret, email passwords) are encrypted with **Fernet** (`SECRETS_ENCRYPTION_KEY`) and decrypted only at the moment of use.
- **Authentication:** Passwords hashed with **Argon2** (`argon2-cffi`, min 10 chars). 15-min JWT access tokens + 14-day rotating refresh tokens (reuse revokes the entire token family). Account lockout after 5 failed attempts for 15 minutes.
- **Webhooks:** WhatsApp `X-Hub-Signature-256` verified with `hmac.compare_digest` on every request; returns `503` if secret is missing, `403` if invalid.
- **Input & Upload Hardening:** Strict Pydantic models (`extra="forbid"`, length caps, regex ID validation). Request body cap (`1 MB` JSON, `20 MB` upload). Upload magic-byte verification (PDF/TXT/DOCX only, `415` otherwise), max 300 PDF pages, random filenames outside web root, control-char stripping.
- **Prompt-Injection Defense:** Untrusted content wrapped inside `<knowledge>`, `<customer_facts>`, `<past_context>`, and `<customer_message>` blocks with delimiter escaping. LLM JSON validated against `LLMResponse` schema; output checked for secret/prompt leaks.
- **Rate Limits & Budgets:** Token-bucket limits per IP (`30/min`), company (`60/min`), and customer (`10/min`). Daily token budget per company with hard stop.
- **Web & Log Hardening:** Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `HSTS`), env-configured CORS allow-list, docs disabled when `ENV=production`, generic 500 error handler, and `LogRedactionFilter` masking phone numbers (last 3 digits kept), emails, and keys.

---

## UI & HCI Design System (Stitch)

Designed in **Stitch** (`Support Agent SaaS Dashboard`, project `13219785788362024978`) and implemented in `frontend/src/`.

- **Palette & Contrast (WCAG AA):** Calm `#F8FAFC` canvas, `#FFFFFF` cards with subtle `1px #E2E8F0` borders, `#0F172A` primary / `#475569` secondary slate text, `#0F766E` teal primary accent, and semantic status badges (green resolved/in-warranty, amber escalated/pending, red urgent/suspended, blue in-progress).
- **Typography:** `Inter` with `tabular-nums` for KPIs, ticket IDs, warranties, and counts.
- **Accessibility:** `44px` minimum touch/click targets on all buttons, inputs, and nav items; `2px` `#0F766E` keyboard focus-visible rings; ARIA landmarks & live regions.
- **Urdu / RTL Support:** `dir="auto"` on main workspace and chat bubbles so Urdu, Roman Urdu, and English render cleanly side by side.
- **Safe Rendering:** Zero `dangerouslySetInnerHTML`; access tokens held in memory only (no `localStorage`); refresh cookies sent with `credentials: "include"`.
- **Responsive Layout:** Fixed 240px desktop sidebar collapsing into a toggle drawer on tablet/mobile.

---

## Project Structure

```text
support-saas/
├── app/
│   ├── main.py                # FastAPI entrypoint, middleware, health & webhook routes
│   ├── config.py              # Environment-driven configuration & limits
│   ├── models.py              # SQLAlchemy 2 ORM models (all multi-tenant tables)
│   ├── db.py                  # Engine & session management (SQLite / PostgreSQL)
│   ├── tenant_scope.py        # Mandatory tenant-scoped query layer
│   ├── security.py            # Hashing, Fernet encryption, output guard, log filter
│   ├── auth.py                # Argon2, JWT, rotating refresh tokens, RBAC deps
│   ├── rate_limit.py          # Token-bucket rate limiter (IP / company / customer)
│   ├── uploads.py             # Magic-byte validation & safe text extraction
│   ├── ingestion.py           # Background manual processing & packet storage
│   ├── vectors.py             # Qdrant local/container + fastembed wrapper
│   ├── llm.py                 # Single LLM provider adapter with fallback & usage log
│   ├── agent_pipeline.py      # Intent -> Product -> RAG -> Guard pipeline
│   ├── agent_tools.py         # Fixed validated tool registry for ticket flow
│   ├── warranty.py            # Sales CSV upload & warranty lookup logic
│   ├── photos.py              # Vision photo parser (serial / error / receipt)
│   ├── routes_*.py            # Modular routers: auth, admin, company, manuals, tickets, dashboard
│   └── channels/              # base.py, whatsapp.py, email_channel.py
├── alembic/                   # Database migrations (0001 -> 0004)
├── frontend/                  # React + Vite + TypeScript dashboard (Stitch HCI UI)
│   └── src/
│       ├── api/client.ts      # Memory-token API client with auto-refresh
│       ├── components/        # Sidebar, StatusBadge
│       ├── pages/             # Login, Dashboard, Conversations, Tickets, Manuals, Admin/Simple
│       └── styles/theme.css   # Design tokens & responsive accessible styles
├── scripts/                   # migrate_tenants, seed_demo, check_keys, backup/restore
├── tests/                     # security/ + phase1/ .. phase5/ (46 tests)
├── docs/                      # PRD, PHASES, MASTER_PROMPTS, SECURITY_AUDIT, setup guides
├── Dockerfile                 # Backend image
├── docker-compose.yml         # Local stack
└── docker-compose.prod.yml    # Production stack (Postgres + Qdrant + Caddy HTTPS)
```

---

## API Overview

| Group | Endpoints |
|---|---|
| **Health** | `GET /health`, `GET /ready` |
| **Auth** | `POST /auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/accept-invite`, `/auth/forgot-password`, `/auth/reset-password`, `GET /me` |
| **Super Admin** | `GET/POST /admin/plans`, `GET/POST /admin/companies`, `PATCH /admin/companies/{id}`, `POST .../suspend`, `.../activate`, `.../invite-admin`, `GET /admin/usage` |
| **Company Admin** | `GET /team`, `POST /team/invite`, `PATCH /team/{user_id}`, `GET/PATCH /settings`, `POST /settings/rotate-api-key`, `GET /audit-logs` |
| **Products & Manuals** | `GET/POST/PATCH/DELETE /products`, `POST /products/{id}/manuals`, `GET /manuals/{id}`, `GET /manuals/{id}/packets`, `PATCH/DELETE /packets/{id}`, `POST /manuals/{id}/reprocess` |
| **Tickets & Warranty** | `POST /sales-records/upload`, `GET /tickets`, `GET /tickets/{id}`, `PATCH /tickets/{id}/status`, `PATCH /tickets/{id}/assign`, `POST /tickets/{id}/notes` |
| **Dashboard** | `GET /conversations`, `GET /conversations/{id}`, `POST .../takeover`, `.../handback`, `.../reply`, `.../close`, `GET/DELETE /customers`, `GET /analytics`, `GET /notifications` |
| **Channels & Chat** | `POST /chat`, `POST /kb/{tenant_id}`, `GET /tickets/{tenant_id}`, `GET/POST /webhook/whatsapp` |

Full details: [`docs/API_OVERVIEW.md`](docs/API_OVERVIEW.md).

---

## Setup Instructions

### 1. Backend (Local Development)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate

pip install -r requirements.txt
pip install -r requirements-dev.txt
cp .env.example .env
# Fill in required keys in .env (see Environment Variables below)

alembic upgrade head
python scripts/seed_demo.py
uvicorn app.main:app --port 8000 --workers 1   # Keep 1 worker for local Qdrant mode
```

### 2. Frontend (Dashboard UI)

```bash
cd frontend
npm install
npm run dev       # Development server (http://localhost:5173)
npm run build     # Production build
```

### 3. Docker Compose (Demo & Production)

```bash
# Local / Demo
docker compose up --build

# Production (PostgreSQL + Qdrant + Caddy auto-HTTPS)
docker compose -f docker-compose.prod.yml up -d --build
```

For full VPS deployment steps, see [`docs/DEPLOY.md`](docs/DEPLOY.md).

---

## Environment Variables

Copy `.env.example` to `.env` (never commit `.env`):

| Variable | Purpose |
|---|---|
| `ENV` | `development` or `production` (disables `/docs` in production) |
| `DATABASE_URL` | SQLite (`sqlite:///data/support.db`) or PostgreSQL (`postgresql://...`) / Supabase URI |
| `QDRANT_URL` | Optional remote/container Qdrant URL (defaults to local disk in `data/qdrant`) |
| `API_KEY_PEPPER` | Server-side secret pepper for hashing company API keys |
| `SECRETS_ENCRYPTION_KEY` | Valid Fernet key for encrypting WhatsApp & email credentials |
| `JWT_SECRET` | Random secret, **minimum 32 characters** |
| `GROQ_API_KEY` | Primary chat LLM provider |
| `GEMINI_API_KEY` | Manual ingestion & photo understanding provider |
| `CEREBRAS_API_KEY` | Optional backup chat provider |
| `OPENROUTER_API_KEY` | Optional last-fallback provider |
| `WA_VERIFY_TOKEN` | Meta webhook verification token |
| `WA_APP_SECRET` | Optional global Meta app secret (companies also store encrypted secrets in DB) |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins (default empty) |
| `SUPER_ADMIN_EMAIL` / `SUPER_ADMIN_PASSWORD` | Used once by `scripts/seed_demo.py` |

Generate a Fernet key locally:
```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

---

## Running Tests

```bash
# Full automated test suite (Phases 0–5: 46 tests, offline/mocked LLM)
python -m pytest tests/ -v

# Individual suites
python -m pytest tests/security/ -v
python -m pytest tests/phase1/ -v
python -m pytest tests/phase2/ -v
python -m pytest tests/phase3/ -v
python -m pytest tests/phase4/ -v
python -m pytest tests/phase5/ -v

# Verify live provider keys (prints OK/FAILED only, never prints keys)
python scripts/check_keys.py

# Security dependency audit
pip-audit -r requirements.txt --no-deps --disable-pip
```

---

## Live Deployment Checklist

- [ ] Set real provider keys and security secrets in `.env` (`API_KEY_PEPPER`, `SECRETS_ENCRYPTION_KEY`, `JWT_SECRET`, `GROQ_API_KEY`, `GEMINI_API_KEY`, `WA_VERIFY_TOKEN`).
- [ ] Run `python scripts/check_keys.py` and confirm active providers report `OK`.
- [ ] Connect PostgreSQL / Supabase (or Mongo if migrating) via `DATABASE_URL` and run `alembic upgrade head`.
- [ ] If migrating from legacy `tenants.json`, run `python scripts/migrate_tenants.py`, save printed API keys, delete `tenants.json`, and rotate old credentials.
- [ ] Configure Meta WhatsApp webhook via `cloudflared tunnel --url http://localhost:8000` (see [`docs/WHATSAPP_SETUP.md`](docs/WHATSAPP_SETUP.md)).
- [ ] Configure Gmail IMAP/SMTP App Password (see [`docs/EMAIL_SETUP.md`](docs/EMAIL_SETUP.md)).
- [ ] Build frontend (`cd frontend && npm install && npm run build`) and verify login + dashboard in browser.

---

## Documentation Index

- [`docs/PRD.md`](docs/PRD.md) — Product Requirements Document
- [`docs/PHASES.md`](docs/PHASES.md) — Phase Plan & Loop Rules
- [`docs/MASTER_PROMPTS.md`](docs/MASTER_PROMPTS.md) — Detailed Phase Prompts
- [`docs/PROGRESS.md`](docs/PROGRESS.md) — Phase Test Results & PRD Criteria Matrix
- [`docs/SECURITY_AUDIT.md`](docs/SECURITY_AUDIT.md) — Security Audit Findings & Status
- [`docs/API_OVERVIEW.md`](docs/API_OVERVIEW.md) — Endpoint Reference
- [`docs/ADMIN_GUIDE.md`](docs/ADMIN_GUIDE.md) — Company Admin Guide
- [`docs/WHATSAPP_SETUP.md`](docs/WHATSAPP_SETUP.md) — Meta Cloud API & Tunnel Setup
- [`docs/EMAIL_SETUP.md`](docs/EMAIL_SETUP.md) — Gmail IMAP/SMTP Setup
- [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) — 5-Minute Live Demo Flow
- [`docs/DEPLOY.md`](docs/DEPLOY.md) — VPS & Per-Client Deployment Guide
- [`docs/KNOWN_LIMITS.md`](docs/KNOWN_LIMITS.md) & [`docs/FUTURE.md`](docs/FUTURE.md) — Limits & Roadmap
