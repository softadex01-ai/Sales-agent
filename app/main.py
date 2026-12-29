import hmac
import json
import logging
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

from . import auth as user_auth
from . import config, db, kb, rate_limit, routes_admin, routes_auth, routes_company, routes_dashboard, routes_manuals, routes_tickets, schemas, security, tenants, uploads
from .agent import handle_message
from .channels import email_channel, whatsapp
from .tenant_scope import TenantScope

logging.basicConfig(level=logging.INFO)
security.install_log_filter()
log = logging.getLogger("main")

GENERIC_AUTH_ERROR = "Invalid credentials"


@asynccontextmanager
async def lifespan(app: FastAPI):
    security.install_log_filter()
    if config.ENV == "production":
        user_auth.validate_jwt_secret()
    db.init()
    if config.ENABLE_EMAIL_POLLER:
        email_channel.start()
    yield


_is_prod = config.ENV == "production"
app = FastAPI(
    title="Support Agent SaaS",
    lifespan=lifespan,
    docs_url=None if _is_prod else "/docs",
    redoc_url=None if _is_prod else "/redoc",
    openapi_url=None if _is_prod else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "Authorization", "X-API-Key", "X-Hub-Signature-256"],
)


@app.middleware("http")
async def security_and_limits_middleware(request: Request, call_next):
    content_type = request.headers.get("content-type", "").lower()
    is_multipart = "multipart/form-data" in content_type
    max_bytes = config.MAX_UPLOAD_BYTES if is_multipart else config.MAX_BODY_BYTES
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > max_bytes:
        return JSONResponse(status_code=413, content={"detail": "Request body too large"})

    client_ip = request.client.host if request.client else "unknown"
    if not rate_limit.ip_limiter.allow(client_ip):
        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    return response


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    log.error("unhandled error on %s: %s", request.url.path, type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.include_router(routes_auth.router)
app.include_router(routes_auth.me_router)
app.include_router(routes_admin.router)
app.include_router(routes_company.router)
app.include_router(routes_manuals.router)
app.include_router(routes_tickets.router)
app.include_router(routes_dashboard.router)


def auth(tenant_id: str, api_key: str | None, authorization: str | None = None) -> dict:
    """Authenticate either a company API key or a Bearer user JWT token."""
    if authorization and authorization.lower().startswith("bearer "):
        user = user_auth.current_user(authorization)
        if user.role == "super_admin":
            raise HTTPException(status_code=403, detail="Super admin cannot access tenant data")
        user_slug = user_auth.get_user_company_slug(user)
        if user_slug != tenant_id:
            raise HTTPException(status_code=404, detail="Not found")
        t = tenants.get(user_slug)
        if not t:
            raise HTTPException(status_code=404, detail="Not found")
    else:
        t = tenants.get(tenant_id)
        if not t or not security.verify_api_key(api_key, t.get("api_key_hash")):
            raise HTTPException(status_code=401, detail=GENERIC_AUTH_ERROR)
        if t.get("status") != "active":
            raise HTTPException(status_code=403, detail=user_auth.SUSPENDED_ERROR)

    if not rate_limit.company_limiter.allow(tenant_id):
        raise HTTPException(status_code=429, detail="Company rate limit exceeded")
    return t


# ---------- Health ----------
@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    try:
        from sqlalchemy import text
        with db.get_session() as s:
            s.execute(text("SELECT 1"))
        return {"status": "ready", "database": "ok"}
    except Exception:
        return JSONResponse(status_code=503, content={"status": "not_ready", "database": "error"})


# ---------- REST (testing + website widget) ----------
@app.post("/chat")
def chat(
    body: schemas.ChatIn,
    x_api_key: str | None = Header(None),
    authorization: str | None = Header(None),
):
    auth(body.tenant_id, x_api_key, authorization)
    cust_key = f"{body.tenant_id}:{body.customer_id}"
    if not rate_limit.customer_limiter.allow(cust_key):
        raise HTTPException(status_code=429, detail="Customer rate limit exceeded")
    return handle_message(body.tenant_id, body.customer_id, body.message, "api")


@app.post("/kb/{tenant_id}")
def upload_kb(
    tenant_id: str,
    file: UploadFile | None = File(None),
    text: str | None = Form(None),
    x_api_key: str | None = Header(None),
    authorization: str | None = Header(None),
):
    schemas.validate_id(tenant_id, "tenant_id")
    auth(tenant_id, x_api_key, authorization)
    content = ""
    source = "text"
    if text:
        if len(text) > config.MAX_TEXT_CHARS:
            raise HTTPException(status_code=400, detail="Text exceeds maximum length")
        content += uploads.strip_control_chars(text)
    if file is not None:
        extracted, stored_name = uploads.validate_and_extract(file)
        content = f"{content}\n{extracted}" if content else extracted
        source = stored_name
    if not content.strip():
        raise HTTPException(status_code=400, detail="No content provided")
    return {"chunks_added": kb.add_text(tenant_id, content, source)}


@app.get("/tickets/{tenant_id}")
def tickets(
    tenant_id: str,
    x_api_key: str | None = Header(None),
    authorization: str | None = Header(None),
):
    schemas.validate_id(tenant_id, "tenant_id")
    auth(tenant_id, x_api_key, authorization)
    return TenantScope(tenant_id).list_tickets()


# ---------- WhatsApp Cloud API ----------
@app.get("/webhook/whatsapp")
def wa_verify(
    mode: str = Query(None, alias="hub.mode"),
    token: str = Query(None, alias="hub.verify_token"),
    challenge: str = Query(None, alias="hub.challenge"),
):
    expected = config.WA_VERIFY_TOKEN
    if not expected:
        raise HTTPException(status_code=503, detail="Webhook verify token not configured")
    if mode == "subscribe" and token and hmac.compare_digest(token, expected):
        return PlainTextResponse(challenge or "")
    raise HTTPException(status_code=403, detail="Forbidden")


def _wa_process(pid: str, sender: str, text: str):
    tid, cfg = tenants.by_wa_phone_id(pid)
    if not tid or not cfg:
        return
    if not rate_limit.customer_limiter.allow(f"{tid}:{sender}"):
        log.warning("customer rate limit hit on whatsapp for tenant=%s", tid)
        return
    result = handle_message(tid, sender, text, "whatsapp")
    sec = tenants.get_channel_secrets(tid)
    wa_token = sec.get("wa_token", "")
    if wa_token:
        whatsapp.send_text(pid, wa_token, sender, result["reply"])


@app.post("/webhook/whatsapp")
async def wa_incoming(request: Request, bg: BackgroundTasks):
    raw = await request.body()
    if len(raw) > config.MAX_BODY_BYTES:
        raise HTTPException(status_code=413, detail="Request body too large")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    pid = whatsapp.extract_phone_number_id(payload)
    secret = ""
    if pid:
        tid, _ = tenants.by_wa_phone_id(pid)
        if tid:
            sec = tenants.get_channel_secrets(tid)
            secret = sec.get("wa_app_secret", "") or ""
    if not secret:
        secret = config.WA_APP_SECRET or ""
    if not secret:
        raise HTTPException(status_code=503, detail="Webhook signature secret not configured")

    if not whatsapp.verify_signature(raw, request.headers.get("X-Hub-Signature-256"), secret):
        raise HTTPException(status_code=403, detail="Invalid signature")

    for msg_pid, sender, text in whatsapp.parse(payload):
        if msg_pid and isinstance(sender, str) and isinstance(text, str):
            bg.add_task(_wa_process, str(msg_pid), sender[:64], text[:2000])
    return {"ok": True}
