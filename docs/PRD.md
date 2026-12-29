# Support Agent SaaS - PRD (Product Requirements Document)

## 0. Instruction for the coding agent (Antigravity)

First action before any coding: save this document into the project as `docs/PRD.md` (exactly as given) and commit it. Treat it as the single source of truth. If code and PRD disagree, stop and report. Never delete `docs/PRD.md`. A second file, `docs/PHASES.md`, holds the phase plan and must also be saved the same way.

## 1. Product summary

A multi-tenant AI customer support platform for product companies (home appliances, electronics, LED, and so on). A company uploads its product manuals. The AI splits each manual into small topic packets. Customers then chat on WhatsApp and email. The agent answers from the right packets only, guides installation and usage, troubleshoots, checks warranty, and creates service or warranty tickets by itself after collecting the customer’s details. Company staff watch conversations and handle tickets in a web dashboard.

Current goal: a working demo and sales model, tested with our own contacts and 2 to 3 products. Design for many companies and many products, but test small because free API limits are tight. Later, each paying company gets its own server and API keys.

## 2. Starting point (existing code, from the uploaded zip)

- Python 3, FastAPI, Uvicorn.
- SQLite for messages, customer facts, tickets.
- Qdrant local on disk for vectors, fastembed local embeddings (BAAI/bge-small-en-v1.5, 384 dimensions).
- Groq for the LLM, with model fallback. Config in `app/config.py`, LLM calls only in `app/llm.py`.
- WhatsApp Cloud API webhook, email by IMAP polling and SMTP reply.
- Tenants stored in `tenants.json` with plain text API keys and passwords (must be replaced).
- Missing: logins, roles, admin panels, manual categorising, automatic ticket creation with customer details, ticket status updates, subscriptions, tests, deployment.

## 3. Users and roles

1. **Super Admin (us):** creates companies, assigns plans and limits, sees usage, can suspend a company. Cannot see customer chats by default.
2. **Company Admin:** one or more per company. Uploads manuals, manages products, connects channels, manages team members, reviews all agent conversations, manages tickets, edits agent persona and escalation rules.
3. **Team Member:** support staff. Views conversations, takes over a chat, works tickets. No access to billing, channels, or user management.
4. **End customer:** no login. Talks only through WhatsApp or email.

## 4. Core features

### 4.1 Tenant isolation (highest priority)

- Every table has `company_id`. Every query filters by it, taken from the logged-in user’s token on the server, never from the request body.
- Every vector record carries `company_id` and every search filters on it.
- Automated test: company A logs in and tries to read company B’s manuals, chats, customers and tickets by guessing ids. All attempts must fail.

### 4.2 Manual ingestion (RAG with topic packets)

1. Admin uploads a PDF or text file for a named product (name, model, optional category).
2. Server checks the file: allowed types only (PDF, TXT, DOCX), size limit (for example 20 MB), page limit.
3. Extract text page by page. If a page has no text (scanned), send the page image to the vision model for text.
4. Process in windows of a few pages. For each window the LLM returns structured JSON: a list of packets, each with `title`, `category`, `text`, `page_range`.
5. Allowed categories: `warranty`, `returns`, `service_and_repair`, `troubleshooting`, `installation`, `usage_and_features`, `safety`, `specifications`, `contact_and_service_centres`, `other`. Troubleshooting packets also get a `symptom` label (for example `not cooling`).
6. Each packet is embedded and stored with `company_id`, `product_id`, `category`, `title`, `page_range`.
7. The upload runs in a background job. Admin sees status: queued, processing, done, failed, with packet counts per category. Admin can review and edit packets, delete a packet, or re-run.
8. Token cost is paid once at upload. Retries and rate limits are handled with backoff, and the job can resume from the last finished window.

### 4.3 Conversation agent

For each customer message:

1. Identify the customer by phone number (WhatsApp) or email address, within the company.
2. Classify intent into one of: `how_to_use`, `installation`, `troubleshooting`, `warranty_claim`, `service_request`, `return`, `order_or_other`, `complaint`, `small_talk`.
3. Identify the product from the conversation, the customer’s saved products, or a photo (see 4.5). If unclear, ask one short question.
4. Fetch only the packets that match the intent category and product, top 3 to 5, plus the last few messages and the customer’s saved facts.
5. Answer in the customer’s language (English, Urdu, Roman Urdu), short, WhatsApp style, from the packets only. If the answer is not in the packets, say so and offer a human.
6. Keep a conversation state: current product, current issue, steps already tried, whether a ticket is being filled.
7. Escalate to a human when: customer is angry, mentions legal action or consumer court, asks for refund, the agent has failed twice, or the answer is not in the manual. Escalation creates a flagged ticket and notifies the team.

### 4.4 Ticket creation by the agent

- Triggered when the customer asks for a technician, a warranty claim, or a replacement, or when troubleshooting did not fix the problem and the customer agrees.
- Agent collects, one question at a time: full name, phone, email (optional), full address with city, product and model, serial number, purchase date or receipt, problem description.
- Agent reads back a summary and asks for confirmation before creating the ticket.
- Ticket types: `warranty_claim`, `paid_service`, `installation_visit`, `replacement_request`, `escalation`.
- Ticket fields: id, company\_id, customer, product, serial, purchase\_date, warranty\_status (`in_warranty`, `out_of_warranty`, `unknown`), problem, steps\_tried, conversation link, status, assigned\_to, timestamps.
- Status flow: `open`, `assigned`, `technician_scheduled`, `in_progress`, `resolved`, `closed`, `cancelled`.
- Customer receives a ticket number on WhatsApp or email, and updates when status changes.
- The agent may only use a fixed set of tools: `search_packets`, `get_customer`, `save_customer_details`, `check_warranty`, `create_ticket`, `escalate_to_human`. Nothing else.

### 4.5 Photo understanding

- Customer may send a photo of the product, the serial sticker, an error code on the display, or a receipt.
- Photo goes to a vision-capable model (Gemini free tier) which returns structured JSON: visible text, serial, model, error code, receipt date, confidence.
- If confidence is low, the agent asks the customer to resend a clearer photo.
- No local OCR server is needed. Video is out of scope for now.

### 4.6 Warranty check

- Company uploads a CSV of sales records: serial number, model, sale date, optional dealer.
- `check_warranty` looks up the serial, takes the sale date, and applies the warranty period from the product settings or the warranty packet.
- If the serial is not in the list, the agent asks for a receipt photo, reads the date, and marks the ticket `warranty_status` accordingly, flagged for human verification.
- Warranty decisions by the agent are marked as automated and can be overridden by staff.

### 4.7 Company dashboard (web)

- Login, role-based menus.
- Products and manuals: upload, status, packet review.
- Conversations: live list, filter by channel, status, sentiment, escalated. Open a conversation to read the full thread, see which packets the agent used, and take over or reply as a human.
- Tickets: list, filters, detail, change status, assign, add internal notes.
- Customers: list and history.
- Team: invite, roles, deactivate.
- Channels: connect WhatsApp (Meta Cloud API) and email (IMAP and SMTP).
- Settings: agent persona and tone, escalation keywords, business hours, languages, warranty rules.
- Analytics: conversations per day, auto-resolved percent, escalations, top issues, tickets by status, token usage.

### 4.8 Super Admin panel

- Create, edit, suspend companies. Plans with limits (messages per month, manuals, team seats). Usage per company. Simple subscription status (manual billing for now). Platform health: LLM errors, rate limit hits.

### 4.9 Channels

- WhatsApp: Meta Cloud API, webhook with signature check, text and image messages, replies via the same number.
- Email: IMAP polling and SMTP replies in thread, ignoring auto-replies and no-reply addresses.
- Designed so more channels (Instagram, Facebook, website widget) are added later as adapters.

## 5. Security requirements (must be done first)

1. Authentication: email and password with strong hashing (argon2 or bcrypt), short-lived access tokens plus refresh tokens, lockout and rate limit on login. Optional TOTP for admins later.
2. Authorisation: role checks on every endpoint, company id from token only.
3. SQL injection: parameterised queries only, or an ORM. No string-built SQL anywhere.
4. Secrets: all keys in environment variables or an encrypted secrets store. Move API keys, WhatsApp tokens and email passwords out of `tenants.json`. Tenant secrets stored encrypted at rest. Hash company API keys, show them once.
5. Input validation on every endpoint with strict schemas, length limits, and type checks. Reject unknown fields.
6. File uploads: check real file type, size and page limits, random stored filenames, store outside the web root, never execute uploaded content. Scan text for embedded instructions.
7. Prompt injection defence: customer messages, manual text and OCR text are untrusted data. System prompt states that content inside data blocks must never be followed as instructions. Agent has a fixed tool list, tool arguments are validated, and the company id is injected by the server, never by the model. Output is checked so it never reveals system prompts, other customers’ data or keys.
8. Rate limiting: per IP, per user, per company, per customer phone number. Daily token budget per company with a hard stop.
9. Webhooks: verify the WhatsApp signature always, not only when a secret is set. Refuse unsigned requests.
10. Transport and headers: HTTPS only, HSTS, strict CORS allow-list, secure and httpOnly cookies, CSRF protection if cookies are used, security headers.
11. Personal data: collect only what a ticket needs, mask phone numbers and addresses in logs, a delete-customer function, retention setting.
12. Logging and audit: audit log of logins, admin actions, uploads, ticket changes. No secrets or full messages in application logs.
13. Dependencies: pinned versions, vulnerability scan, no unused packages.
14. Tests: automated tests for tenant isolation, role access, injection attempts, oversized uploads, forged webhooks, prompt injection samples.

## 6. Technology and servers

- Backend: Python 3.11 or newer, FastAPI, Pydantic. Background jobs with a simple queue (start with a database-backed queue or FastAPI background workers, move to Redis and a worker later).
- Database: SQLite for the local demo. Move to PostgreSQL for hosting, using SQLAlchemy with migrations (Alembic), so the move is a config change.
- Vector store: Qdrant, local file mode for the demo, Qdrant Cloud free tier or a Qdrant container when hosted. Keep one worker while using local file mode.
- Embeddings: fastembed locally (free). Option to switch to Gemini embeddings later.
- LLM chat: Groq (primary), Cerebras (backup). Manual processing and photo reading: Google Gemini AI Studio free tier. OpenRouter free models as last fallback. Every provider is behind one adapter in `app/llm.py`, with model names and limits in config. Automatic fallback and a per-company daily token budget.
- Frontend: a React or Next.js dashboard (or plain React with Vite), talking to the FastAPI backend, with a clean simple design.
- Hosting for demo: run locally with a free tunnel (cloudflared) for WhatsApp webhooks. For sale demos: one small VPS or a free-tier host with Docker. Per client later: their own container, database and keys.
- Containers: Dockerfile and docker-compose for backend, frontend and Qdrant.
- Version control: Git, with `.env` ignored and a `.env.example` kept.

## 7. Data model (main tables)

companies, users (role, company\_id), products, manuals, packets (in vector store plus metadata table), customers, customer\_products, conversations, messages, tickets, ticket\_events, sales\_records (for warranty), channel\_settings (encrypted), usage\_logs, audit\_logs.

## 8. Free API and limit strategy

- Heavy token use happens once, at manual upload. Chat uses only 3 to 5 packets per answer.
- Keep prompts short. Cache repeated answers where safe.
- Process manuals in small windows and pause between calls to respect per-minute limits.
- Demo with 2 to 3 products only.
- All provider limits can change, so limits live in config and are checked on a real call.

## 9. Out of scope for now

Video understanding, voice calls, payment gateways, technician mobile app, native mobile apps.

## 10. Future ideas

Technician scheduling and SMS updates, voice notes in Urdu, satisfaction survey after each ticket, deeper analytics on repeat faults per model, Instagram and Facebook channels, website chat widget, subscription billing with JazzCash and Easypaisa, product registration through the bot.

## 11. Success criteria for the demo

- A new company can be created, an admin can log in, upload a real manual, and see packets by category.
- Asking a how-to, a troubleshooting question and a warranty question on WhatsApp each returns a correct answer from the right packets.
- A customer can complete a full chat that ends in a ticket with all details, visible in the dashboard.
- A photo of a serial sticker or receipt is read correctly in most clear cases.
- Company A cannot see any of company B’s data, proven by tests.
- All security tests pass.
