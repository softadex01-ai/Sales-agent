"""Database-backed tenant lookup with 30-second in-memory TTL cache."""
import json
import threading
import time

from sqlalchemy import select

from . import config, db, security
from .models import Company

_lock = threading.Lock()
_cache_by_slug: dict[str, tuple[float, dict | None]] = {}
_cache_by_wa: dict[str, tuple[float, tuple[str | None, dict | None]]] = {}


def clear_cache() -> None:
    """Clear in-memory company caches (used after updates or in tests)."""
    with _lock:
        _cache_by_slug.clear()
        _cache_by_wa.clear()


def _to_public_dict(row: Company) -> dict:
    try:
        keywords = json.loads(row.escalation_keywords) if row.escalation_keywords else []
    except ValueError:
        keywords = []
    return {
        "id": row.id,
        "slug": row.slug,
        "name": row.name,
        "persona": row.persona,
        "escalation_keywords": keywords,
        "api_key_hash": row.api_key_hash,
        "wa_phone_number_id": row.wa_phone_number_id or "",
        "channel_secrets_encrypted": row.channel_secrets_encrypted or "",
        "plan": row.plan,
        "status": row.status,
        "daily_token_budget": int(row.daily_token_budget or config.DEFAULT_DAILY_TOKEN_BUDGET),
    }


def get(slug: str) -> dict | None:
    """Return company metadata by slug, cached for COMPANY_CACHE_TTL_SECONDS."""
    if not slug:
        return None
    now = time.monotonic()
    ttl = config.COMPANY_CACHE_TTL_SECONDS
    with _lock:
        cached = _cache_by_slug.get(slug)
        if cached and now - cached[0] < ttl:
            return cached[1]
    with db.get_session() as s:
        row = s.execute(select(Company).where(Company.slug == slug)).scalar_one_or_none()
        data = _to_public_dict(row) if row else None
    with _lock:
        _cache_by_slug[slug] = (now, data)
    return data


def get_channel_secrets(slug: str) -> dict:
    """Decrypt channel secrets for a company only at the moment of use."""
    company = get(slug)
    if not company:
        return {}
    return security.decrypt_secrets(company.get("channel_secrets_encrypted"))


def by_wa_phone_id(phone_number_id: str) -> tuple[str | None, dict | None]:
    """Lookup company slug and metadata by WhatsApp phone_number_id."""
    if not phone_number_id:
        return None, None
    now = time.monotonic()
    ttl = config.COMPANY_CACHE_TTL_SECONDS
    with _lock:
        cached = _cache_by_wa.get(phone_number_id)
        if cached and now - cached[0] < ttl:
            return cached[1]
    with db.get_session() as s:
        row = s.execute(
            select(Company).where(Company.wa_phone_number_id == phone_number_id)
        ).scalar_one_or_none()
        result = (row.slug, _to_public_dict(row)) if row else (None, None)
    with _lock:
        _cache_by_wa[phone_number_id] = (now, result)
    return result


def list_active_with_email() -> list[tuple[str, dict]]:
    """Return active companies that have encrypted channel secrets configured."""
    with db.get_session() as s:
        rows = s.execute(
            select(Company).where(
                Company.status == "active",
                Company.channel_secrets_encrypted != "",
            )
        ).scalars().all()
    out = []
    for r in rows:
        data = _to_public_dict(r)
        secrets = security.decrypt_secrets(data.get("channel_secrets_encrypted"))
        em = secrets.get("email")
        if isinstance(em, dict) and em.get("user") and em.get("password"):
            out.append((r.slug, {**data, "email": em}))
    return out
