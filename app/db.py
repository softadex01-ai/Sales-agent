"""Database engine and session management using SQLAlchemy 2."""
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from . import config
from .models import Base

os.makedirs(config.DATA_DIR, exist_ok=True)


def _make_engine(url: str):
    connect_args = {"check_same_thread": False, "timeout": 10} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, future=True)


engine = _make_engine(config.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def reconfigure(database_url: str) -> None:
    """Reconfigure engine and session factory (used by tests with temp DB)."""
    global engine, SessionLocal
    engine.dispose()
    engine = _make_engine(database_url)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_session() -> Session:
    return SessionLocal()


def init() -> None:
    """Create tables if they do not exist."""
    Base.metadata.create_all(bind=engine)


# Scoped convenience wrappers (all delegate to tenant_scope)
def add_message(tenant: str, customer: str, channel: str, role: str, content: str) -> None:
    from .tenant_scope import TenantScope
    TenantScope(tenant).add_message(customer, channel, role, content)


def last_messages(tenant: str, customer: str, n: int = 6) -> list[dict]:
    from .tenant_scope import TenantScope
    return TenantScope(tenant).last_messages(customer, n)


def count_user_messages(tenant: str, customer: str) -> int:
    from .tenant_scope import TenantScope
    return TenantScope(tenant).count_user_messages(customer)


def get_facts(tenant: str, customer: str) -> list:
    from .tenant_scope import TenantScope
    return TenantScope(tenant).get_facts(customer)


def set_facts(tenant: str, customer: str, facts: list) -> None:
    from .tenant_scope import TenantScope
    TenantScope(tenant).set_facts(customer, facts)


def create_ticket(tenant: str, customer: str, channel: str, summary: str, sentiment: str) -> int:
    from .tenant_scope import TenantScope
    return TenantScope(tenant).create_ticket(customer, channel, summary, sentiment)


def list_tickets(tenant: str, limit: int = 100) -> list[dict]:
    from .tenant_scope import TenantScope
    return TenantScope(tenant).list_tickets(limit)


def log_usage(tenant: str, customer: str | None, model: str, prompt_tokens: int, completion_tokens: int) -> None:
    from .tenant_scope import TenantScope
    TenantScope(tenant).log_usage(customer, model, prompt_tokens, completion_tokens)


def tokens_used_today(tenant: str) -> int:
    from .tenant_scope import TenantScope
    return TenantScope(tenant).tokens_used_today()
