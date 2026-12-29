"""Single tenant-scoped data access module. Every query requires a non-empty company id."""
import json
import time
from datetime import datetime, timezone

from sqlalchemy import func, select

from . import db
from .models import Fact, Message, Ticket, UsageLog


class TenantScope:
    """Enforces mandatory tenant (company_id/slug) filtering on all DB operations."""

    def __init__(self, tenant: str):
        if not tenant or not isinstance(tenant, str) or not tenant.strip():
            raise ValueError("Tenant identifier is required")
        self.tenant = tenant.strip()

    def add_message(self, customer: str, channel: str, role: str, content: str) -> None:
        with db.get_session() as s:
            s.add(
                Message(
                    tenant=self.tenant,
                    customer=customer,
                    channel=channel,
                    role=role,
                    content=content,
                    ts=time.time(),
                )
            )
            s.commit()

    def last_messages(self, customer: str, n: int = 6) -> list[dict]:
        with db.get_session() as s:
            stmt = (
                select(Message.role, Message.content)
                .where(Message.tenant == self.tenant, Message.customer == customer)
                .order_by(Message.id.desc())
                .limit(n)
            )
            rows = s.execute(stmt).all()
        return [{"role": r.role, "content": r.content} for r in reversed(rows)]

    def count_user_messages(self, customer: str) -> int:
        with db.get_session() as s:
            stmt = select(func.count(Message.id)).where(
                Message.tenant == self.tenant,
                Message.customer == customer,
                Message.role == "user",
            )
            return int(s.execute(stmt).scalar() or 0)

    def get_facts(self, customer: str) -> list:
        with db.get_session() as s:
            stmt = select(Fact.facts).where(
                Fact.tenant == self.tenant, Fact.customer == customer
            )
            raw = s.execute(stmt).scalar_one_or_none()
        return json.loads(raw) if raw else []

    def set_facts(self, customer: str, facts: list) -> None:
        payload = json.dumps(facts, ensure_ascii=False)
        with db.get_session() as s:
            existing = s.get(Fact, (self.tenant, customer))
            if existing:
                existing.facts = payload
            else:
                s.add(Fact(tenant=self.tenant, customer=customer, facts=payload))
            s.commit()

    def create_ticket(self, customer: str, channel: str, summary: str, sentiment: str) -> int:
        with db.get_session() as s:
            ticket = Ticket(
                tenant=self.tenant,
                customer=customer,
                channel=channel,
                summary=summary,
                sentiment=sentiment,
                status="open",
                ts=time.time(),
            )
            s.add(ticket)
            s.commit()
            return int(ticket.id)

    def list_tickets(self, limit: int = 100) -> list[dict]:
        safe_limit = max(1, min(int(limit), 500))
        with db.get_session() as s:
            stmt = (
                select(Ticket)
                .where(Ticket.tenant == self.tenant)
                .order_by(Ticket.id.desc())
                .limit(safe_limit)
            )
            rows = s.execute(stmt).scalars().all()
        return [
            {
                "id": r.id,
                "tenant": r.tenant,
                "customer": r.customer,
                "channel": r.channel,
                "summary": r.summary,
                "sentiment": r.sentiment,
                "status": r.status,
                "ts": r.ts,
            }
            for r in rows
        ]

    def log_usage(
        self,
        customer: str | None,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
    ) -> None:
        p = max(0, int(prompt_tokens))
        c = max(0, int(completion_tokens))
        with db.get_session() as s:
            s.add(
                UsageLog(
                    tenant=self.tenant,
                    customer=customer,
                    model=model,
                    prompt_tokens=p,
                    completion_tokens=c,
                    total_tokens=p + c,
                    ts=time.time(),
                )
            )
            s.commit()

    def tokens_used_today(self) -> int:
        now = datetime.now(timezone.utc)
        start_of_day = datetime(now.year, now.month, now.day, tzinfo=timezone.utc).timestamp()
        with db.get_session() as s:
            stmt = select(func.coalesce(func.sum(UsageLog.total_tokens), 0)).where(
                UsageLog.tenant == self.tenant,
                UsageLog.ts >= start_of_day,
            )
            return int(s.execute(stmt).scalar() or 0)
