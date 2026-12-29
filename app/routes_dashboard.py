"""Phase 4 dashboard routes: conversations, human take-over, customers, analytics, notifications."""
import time

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from . import auth, db
from .models import Conversation, Customer, Message, Notification, Ticket, UsageLog, User

router = APIRouter(tags=["dashboard"])
_staff = Depends(auth.require_role("company_admin", "team_member"))
_admin = Depends(auth.require_role("company_admin"))


class ReplyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(..., min_length=1, max_length=2000)


class TakeoverIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    note: str = Field(default="", max_length=500)


@router.get("/conversations")
def list_conversations(
    channel: str | None = Query(None),
    status: str | None = Query(None),
    sentiment: str | None = Query(None),
    escalated: bool | None = Query(None),
    user: User = _staff,
):
    with db.get_session() as s:
        stmt = select(Conversation).where(Conversation.company_id == user.company_id)
        if channel:
            stmt = stmt.where(Conversation.channel == channel)
        if status:
            stmt = stmt.where(Conversation.status == status)
        if sentiment:
            stmt = stmt.where(Conversation.sentiment == sentiment)
        if escalated is not None:
            stmt = stmt.where(Conversation.escalated == escalated)
        rows = s.execute(stmt.order_by(Conversation.last_message_at.desc()).limit(200)).scalars().all()
    return [
        {
            "id": r.id,
            "customer_id": r.customer_id,
            "channel": r.channel,
            "mode": r.mode,
            "status": r.status,
            "escalated": r.escalated,
            "sentiment": r.sentiment,
            "handoff_note": r.handoff_note,
            "last_message_at": r.last_message_at,
        }
        for r in rows
    ]


@router.get("/conversations/{conversation_id}")
def get_conversation_detail(conversation_id: str, user: User = _staff):
    slug = auth.get_user_company_slug(user)
    with db.get_session() as s:
        conv = s.execute(
            select(Conversation).where(Conversation.id == conversation_id, Conversation.company_id == user.company_id)
        ).scalar_one_or_none()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        cust = s.get(Customer, conv.customer_id)
        msgs = s.execute(
            select(Message)
            .where(Message.tenant == slug, Message.customer == (cust.external_id if cust else ""))
            .order_by(Message.id)
        ).scalars().all()
        return {
            "id": conv.id,
            "customer_id": conv.customer_id,
            "channel": conv.channel,
            "mode": conv.mode,
            "status": conv.status,
            "escalated": conv.escalated,
            "sentiment": conv.sentiment,
            "handoff_note": conv.handoff_note,
            "messages": [
                {
                    "id": m.id,
                    "role": m.role,
                    "content": m.content,
                    "packet_ids_json": m.packet_ids_json,
                    "ts": m.ts,
                }
                for m in msgs
            ],
        }


@router.post("/conversations/{conversation_id}/takeover")
def takeover_conversation(conversation_id: str, body: TakeoverIn | None = None, user: User = _staff):
    with db.get_session() as s:
        conv = s.execute(
            select(Conversation).where(Conversation.id == conversation_id, Conversation.company_id == user.company_id)
        ).scalar_one_or_none()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        conv.mode = "human"
        if body and body.note:
            conv.handoff_note = body.note
        conv.updated_at = time.time()
        s.commit()
        return {"id": conv.id, "mode": conv.mode, "handoff_note": conv.handoff_note}


@router.post("/conversations/{conversation_id}/handback")
def handback_conversation(conversation_id: str, user: User = _staff):
    with db.get_session() as s:
        conv = s.execute(
            select(Conversation).where(Conversation.id == conversation_id, Conversation.company_id == user.company_id)
        ).scalar_one_or_none()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        conv.mode = "agent"
        conv.updated_at = time.time()
        s.commit()
        return {"id": conv.id, "mode": conv.mode}


@router.post("/conversations/{conversation_id}/reply")
def staff_reply(conversation_id: str, body: ReplyIn, user: User = _staff):
    slug = auth.get_user_company_slug(user)
    with db.get_session() as s:
        conv = s.execute(
            select(Conversation).where(Conversation.id == conversation_id, Conversation.company_id == user.company_id)
        ).scalar_one_or_none()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        cust = s.get(Customer, conv.customer_id)
        s.add(
            Message(
                tenant=slug,
                customer=cust.external_id if cust else "",
                channel=conv.channel,
                role="assistant",
                content=body.text,
                ts=time.time(),
            )
        )
        conv.last_message_at = time.time()
        conv.updated_at = time.time()
        s.commit()
        return {"ok": True, "mode": conv.mode}


@router.post("/conversations/{conversation_id}/close")
def close_conversation(conversation_id: str, user: User = _staff):
    with db.get_session() as s:
        conv = s.execute(
            select(Conversation).where(Conversation.id == conversation_id, Conversation.company_id == user.company_id)
        ).scalar_one_or_none()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        conv.status = "closed"
        conv.updated_at = time.time()
        s.commit()
        return {"id": conv.id, "status": conv.status}


@router.get("/customers")
def list_customers(user: User = _staff):
    with db.get_session() as s:
        rows = s.execute(
            select(Customer).where(Customer.company_id == user.company_id).order_by(Customer.created_at.desc()).limit(200)
        ).scalars().all()
    return [
        {
            "id": r.id,
            "channel": r.channel,
            "external_id": r.external_id,
            "name": r.name,
            "phone": r.phone,
            "email": r.email,
            "city": r.city,
        }
        for r in rows
    ]


@router.delete("/customers/{customer_id}")
def delete_customer(customer_id: str, user: User = _admin):
    slug = auth.get_user_company_slug(user)
    with db.get_session() as s:
        cust = s.execute(
            select(Customer).where(Customer.id == customer_id, Customer.company_id == user.company_id)
        ).scalar_one_or_none()
        if not cust:
            raise HTTPException(status_code=404, detail="Customer not found")
        ext_id = cust.external_id
        s.query(Message).filter(Message.tenant == slug, Message.customer == ext_id).delete()
        s.query(Conversation).filter(Conversation.company_id == user.company_id, Conversation.customer_id == customer_id).delete()
        s.delete(cust)
        s.commit()
    return {"ok": True}


@router.get("/analytics")
def company_analytics(user: User = _staff):
    slug = auth.get_user_company_slug(user)
    with db.get_session() as s:
        total_conv = int(
            s.execute(select(func.count(Conversation.id)).where(Conversation.company_id == user.company_id)).scalar() or 0
        )
        escalated_conv = int(
            s.execute(
                select(func.count(Conversation.id)).where(
                    Conversation.company_id == user.company_id,
                    Conversation.escalated.is_(True),
                )
            ).scalar()
            or 0
        )
        ticket_rows = s.execute(
            select(Ticket.status, func.count(Ticket.id)).where(Ticket.tenant == slug).group_by(Ticket.status)
        ).all()
        tickets_by_status = {r[0]: int(r[1]) for r in ticket_rows}
        total_tokens = int(
            s.execute(
                select(func.coalesce(func.sum(UsageLog.total_tokens), 0)).where(UsageLog.tenant == slug)
            ).scalar()
            or 0
        )
    auto_resolved = max(0, total_conv - escalated_conv)
    auto_resolved_pct = round((auto_resolved / total_conv) * 100, 1) if total_conv else 0.0
    return {
        "conversations_total": total_conv,
        "escalations": escalated_conv,
        "auto_resolved_percent": auto_resolved_pct,
        "tickets_by_status": tickets_by_status,
        "total_tokens": total_tokens,
    }


@router.get("/notifications")
def list_notifications(user: User = _staff):
    with db.get_session() as s:
        rows = s.execute(
            select(Notification)
            .where(Notification.company_id == user.company_id)
            .order_by(Notification.created_at.desc())
            .limit(100)
        ).scalars().all()
    return [
        {"id": r.id, "ticket_id": r.ticket_id, "kind": r.kind, "message": r.message, "read": r.read, "created_at": r.created_at}
        for r in rows
    ]
