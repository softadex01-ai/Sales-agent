"""SQLAlchemy 2 ORM models (Phase 0 + Phase 1)."""
import time
import uuid

from sqlalchemy import (
    Boolean,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase


def _uuid() -> str:
    return uuid.uuid4().hex


class Base(DeclarativeBase):
    pass


class Plan(Base):
    __tablename__ = "plans"

    id = Column(String(64), primary_key=True, default=_uuid)
    name = Column(String(64), unique=True, nullable=False)
    max_messages_per_month = Column(Integer, nullable=False, default=1000)
    max_manuals = Column(Integer, nullable=False, default=5)
    max_team_seats = Column(Integer, nullable=False, default=5)
    created_at = Column(Float, nullable=False, default=time.time)


class Company(Base):
    __tablename__ = "companies"

    id = Column(String(64), primary_key=True, default=_uuid)
    slug = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(200), nullable=False)
    persona = Column(Text, nullable=False, default="")
    escalation_keywords = Column(Text, nullable=False, default="[]")
    api_key_hash = Column(String(128), nullable=False)
    channel_secrets_encrypted = Column(Text, nullable=False, default="")
    wa_phone_number_id = Column(String(64), nullable=True, index=True)
    plan = Column(String(64), nullable=False, default="demo")
    plan_id = Column(String(64), ForeignKey("plans.id"), nullable=True)
    status = Column(String(32), nullable=False, default="active")
    daily_token_budget = Column(Integer, nullable=False, default=50000)
    ticket_prefix = Column(String(10), nullable=False, default="TKT")
    ticket_counter = Column(Integer, nullable=False, default=0)
    created_at = Column(Float, nullable=False, default=time.time)


class User(Base):
    __tablename__ = "users"

    id = Column(String(64), primary_key=True, default=_uuid)
    company_id = Column(String(64), ForeignKey("companies.id"), nullable=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, default="team_member")
    status = Column(String(32), nullable=False, default="active")
    failed_logins = Column(Integer, nullable=False, default=0)
    locked_until = Column(Float, nullable=True)
    last_login_at = Column(Float, nullable=True)
    created_at = Column(Float, nullable=False, default=time.time)


class Invitation(Base):
    __tablename__ = "invitations"

    id = Column(String(64), primary_key=True, default=_uuid)
    company_id = Column(String(64), ForeignKey("companies.id"), nullable=False, index=True)
    email = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, default="team_member")
    token_hash = Column(String(128), unique=True, nullable=False, index=True)
    expires_at = Column(Float, nullable=False)
    used_at = Column(Float, nullable=True)
    created_by = Column(String(64), nullable=True)
    created_at = Column(Float, nullable=False, default=time.time)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(String(64), primary_key=True, default=_uuid)
    user_id = Column(String(64), ForeignKey("users.id"), nullable=False, index=True)
    family_id = Column(String(64), nullable=False, index=True)
    token_hash = Column(String(128), unique=True, nullable=False, index=True)
    expires_at = Column(Float, nullable=False)
    revoked_at = Column(Float, nullable=True)
    user_agent = Column(String(255), nullable=False, default="")
    created_at = Column(Float, nullable=False, default=time.time)


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id = Column(String(64), primary_key=True, default=_uuid)
    user_id = Column(String(64), ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(128), unique=True, nullable=False, index=True)
    expires_at = Column(Float, nullable=False)
    used_at = Column(Float, nullable=True)
    created_at = Column(Float, nullable=False, default=time.time)


class Product(Base):
    __tablename__ = "products"

    id = Column(String(64), primary_key=True, default=_uuid)
    company_id = Column(String(64), ForeignKey("companies.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    model = Column(String(128), nullable=False, default="")
    category = Column(String(100), nullable=False, default="")
    warranty_months = Column(Integer, nullable=False, default=12)
    created_at = Column(Float, nullable=False, default=time.time)


class Customer(Base):
    __tablename__ = "customers"

    id = Column(String(64), primary_key=True, default=_uuid)
    company_id = Column(String(64), ForeignKey("companies.id"), nullable=False, index=True)
    channel = Column(String(32), nullable=False)
    external_id = Column(String(128), nullable=False)
    name = Column(String(200), nullable=False, default="")
    phone = Column(String(64), nullable=False, default="")
    email = Column(String(255), nullable=False, default="")
    address = Column(Text, nullable=False, default="")
    city = Column(String(100), nullable=False, default="")
    created_at = Column(Float, nullable=False, default=time.time)

    __table_args__ = (
        UniqueConstraint("company_id", "channel", "external_id", name="uq_customer_company_channel_ext"),
    )


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String(64), primary_key=True, default=_uuid)
    company_id = Column(String(64), ForeignKey("companies.id"), nullable=False, index=True)
    customer_id = Column(String(64), ForeignKey("customers.id"), nullable=False, index=True)
    channel = Column(String(32), nullable=False)
    mode = Column(String(16), nullable=False, default="agent")
    status = Column(String(32), nullable=False, default="open")
    escalated = Column(Boolean, nullable=False, default=False)
    sentiment = Column(String(32), nullable=False, default="neutral")
    handoff_note = Column(Text, nullable=False, default="")
    state_json = Column(Text, nullable=False, default="{}")
    last_message_at = Column(Float, nullable=False, default=time.time)
    created_at = Column(Float, nullable=False, default=time.time)
    updated_at = Column(Float, nullable=False, default=time.time)


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant = Column(String(64), nullable=False, index=True)
    customer = Column(String(64), nullable=False, index=True)
    channel = Column(String(32), nullable=False)
    role = Column(String(32), nullable=False)
    content = Column(Text, nullable=False)
    packet_ids_json = Column(Text, nullable=False, default="[]")
    prompt_tokens = Column(Integer, nullable=False, default=0)
    completion_tokens = Column(Integer, nullable=False, default=0)
    ts = Column(Float, nullable=False, default=time.time)

    __table_args__ = (Index("idx_msg", "tenant", "customer", "id"),)


class Fact(Base):
    __tablename__ = "facts"

    tenant = Column(String(64), primary_key=True)
    customer = Column(String(64), primary_key=True)
    facts = Column(Text, nullable=False, default="[]")


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ticket_number = Column(String(32), nullable=True, index=True)
    tenant = Column(String(64), nullable=False, index=True)
    customer = Column(String(64), nullable=False, index=True)
    channel = Column(String(32), nullable=False)
    ticket_type = Column(String(32), nullable=False, default="escalation")
    product_id = Column(String(64), nullable=True)
    serial = Column(String(128), nullable=False, default="")
    purchase_date = Column(String(32), nullable=False, default="")
    warranty_status = Column(String(32), nullable=False, default="unknown")
    warranty_source = Column(String(32), nullable=False, default="none")
    summary = Column(Text, nullable=False)
    problem = Column(Text, nullable=False, default="")
    steps_tried_json = Column(Text, nullable=False, default="[]")
    name = Column(String(200), nullable=False, default="")
    phone = Column(String(64), nullable=False, default="")
    email = Column(String(255), nullable=False, default="")
    address = Column(Text, nullable=False, default="")
    city = Column(String(100), nullable=False, default="")
    sentiment = Column(String(32), nullable=False, default="neutral")
    status = Column(String(32), nullable=False, default="open")
    assigned_to = Column(String(64), nullable=True)
    needs_human_verification = Column(Boolean, nullable=False, default=False)
    ts = Column(Float, nullable=False, default=time.time)
    updated_at = Column(Float, nullable=False, default=time.time)


class TicketEvent(Base):
    __tablename__ = "ticket_events"

    id = Column(String(64), primary_key=True, default=_uuid)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False, index=True)
    company_id = Column(String(64), ForeignKey("companies.id"), nullable=False, index=True)
    actor = Column(String(64), nullable=False, default="system")
    event = Column(String(64), nullable=False)
    from_status = Column(String(32), nullable=True)
    to_status = Column(String(32), nullable=True)
    note = Column(Text, nullable=False, default="")
    created_at = Column(Float, nullable=False, default=time.time)


class UsageLog(Base):
    __tablename__ = "usage_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant = Column(String(64), nullable=False, index=True)
    customer = Column(String(64), nullable=True)
    model = Column(String(128), nullable=False, default="")
    prompt_tokens = Column(Integer, nullable=False, default=0)
    completion_tokens = Column(Integer, nullable=False, default=0)
    total_tokens = Column(Integer, nullable=False, default=0)
    ts = Column(Float, nullable=False, default=time.time)

    __table_args__ = (Index("idx_usage_tenant_ts", "tenant", "ts"),)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(64), primary_key=True, default=_uuid)
    company_id = Column(String(64), nullable=True, index=True)
    user_id = Column(String(64), nullable=True, index=True)
    action = Column(String(64), nullable=False, index=True)
    target_type = Column(String(64), nullable=False, default="")
    target_id = Column(String(64), nullable=False, default="")
    ip = Column(String(64), nullable=False, default="")
    meta = Column(Text, nullable=False, default="{}")
    created_at = Column(Float, nullable=False, default=time.time)


class Manual(Base):
    __tablename__ = "manuals"

    id = Column(String(64), primary_key=True, default=_uuid)
    company_id = Column(String(64), ForeignKey("companies.id"), nullable=False, index=True)
    product_id = Column(String(64), ForeignKey("products.id"), nullable=False, index=True)
    filename_original = Column(String(255), nullable=False)
    stored_path = Column(String(500), nullable=False)
    content_hash = Column(String(128), nullable=False, default="")
    status = Column(String(32), nullable=False, default="queued")
    pages = Column(Integer, nullable=False, default=0)
    windows_total = Column(Integer, nullable=False, default=0)
    windows_done = Column(Integer, nullable=False, default=0)
    packets_count = Column(Integer, nullable=False, default=0)
    error = Column(Text, nullable=False, default="")
    created_at = Column(Float, nullable=False, default=time.time)


class Packet(Base):
    __tablename__ = "packets"

    id = Column(String(64), primary_key=True, default=_uuid)
    company_id = Column(String(64), ForeignKey("companies.id"), nullable=False, index=True)
    product_id = Column(String(64), ForeignKey("products.id"), nullable=False, index=True)
    manual_id = Column(String(64), ForeignKey("manuals.id"), nullable=False, index=True)
    category = Column(String(64), nullable=False, index=True)
    symptom = Column(String(128), nullable=False, default="")
    title = Column(String(120), nullable=False)
    text = Column(Text, nullable=False)
    text_hash = Column(String(64), nullable=False, index=True)
    page_from = Column(Integer, nullable=False, default=1)
    page_to = Column(Integer, nullable=False, default=1)
    edited_by_human = Column(Boolean, nullable=False, default=False)
    created_at = Column(Float, nullable=False, default=time.time)

    __table_args__ = (
        UniqueConstraint("manual_id", "text_hash", name="uq_packet_manual_hash"),
    )


class CustomerProduct(Base):
    __tablename__ = "customer_products"

    id = Column(String(64), primary_key=True, default=_uuid)
    company_id = Column(String(64), ForeignKey("companies.id"), nullable=False, index=True)
    customer_id = Column(String(64), ForeignKey("customers.id"), nullable=False, index=True)
    product_id = Column(String(64), ForeignKey("products.id"), nullable=False)
    serial = Column(String(128), nullable=False, default="")
    purchase_date = Column(String(32), nullable=False, default="")
    created_at = Column(Float, nullable=False, default=time.time)


class SalesRecord(Base):
    __tablename__ = "sales_records"

    id = Column(String(64), primary_key=True, default=_uuid)
    company_id = Column(String(64), ForeignKey("companies.id"), nullable=False, index=True)
    serial = Column(String(128), nullable=False, index=True)
    model = Column(String(128), nullable=False, default="")
    sale_date = Column(String(32), nullable=False)
    dealer = Column(String(200), nullable=False, default="")
    created_at = Column(Float, nullable=False, default=time.time)

    __table_args__ = (
        UniqueConstraint("company_id", "serial", name="uq_sales_company_serial"),
    )


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(String(64), primary_key=True, default=_uuid)
    company_id = Column(String(64), ForeignKey("companies.id"), nullable=False, index=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=True)
    kind = Column(String(64), nullable=False, default="ticket_created")
    message = Column(Text, nullable=False, default="")
    read = Column(Boolean, nullable=False, default=False)
    created_at = Column(Float, nullable=False, default=time.time)
