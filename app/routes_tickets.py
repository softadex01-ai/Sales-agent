"""Phase 3 routes: sales records CSV upload and company-scoped ticket management API."""
import time
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from . import auth, db, warranty
from .models import Company, Ticket, TicketEvent, User

router = APIRouter(tags=["tickets"])
_admin = Depends(auth.require_role("company_admin"))
_staff = Depends(auth.require_role("company_admin", "team_member"))

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "open": {"assigned", "cancelled", "in_progress"},
    "assigned": {"technician_scheduled", "in_progress", "cancelled"},
    "technician_scheduled": {"in_progress", "resolved", "cancelled"},
    "in_progress": {"resolved", "cancelled"},
    "resolved": {"closed", "in_progress"},
    "closed": set(),
    "cancelled": set(),
}


class StatusUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["open", "assigned", "technician_scheduled", "in_progress", "resolved", "closed", "cancelled"]
    note: str = Field(default="", max_length=500)


class AssignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assigned_to: str = Field(..., min_length=1, max_length=64)


class NoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    note: str = Field(..., min_length=1, max_length=1000)


def _ticket_dict(t: Ticket) -> dict:
    return {
        "id": t.id,
        "ticket_number": t.ticket_number,
        "tenant": t.tenant,
        "customer": t.customer,
        "channel": t.channel,
        "ticket_type": t.ticket_type,
        "serial": t.serial,
        "warranty_status": t.warranty_status,
        "warranty_source": t.warranty_source,
        "summary": t.summary,
        "problem": t.problem,
        "name": t.name,
        "phone": t.phone,
        "email": t.email,
        "address": t.address,
        "city": t.city,
        "sentiment": t.sentiment,
        "status": t.status,
        "assigned_to": t.assigned_to,
        "needs_human_verification": t.needs_human_verification,
        "ts": t.ts,
    }


@router.post("/sales-records/upload")
def upload_sales_records(file: UploadFile = File(...), user: User = _admin):
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=415, detail="Only CSV files are allowed")
    raw = file.file.read(5 * 1024 * 1024 + 1)
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV exceeds 5 MB limit")
    return warranty.upload_sales_csv(user.company_id, raw)


@router.get("/tickets")
def list_company_tickets(
    status: str | None = Query(None),
    ticket_type: str | None = Query(None),
    assigned_to: str | None = Query(None),
    search: str | None = Query(None),
    user: User = _staff,
):
    slug = auth.get_user_company_slug(user)
    with db.get_session() as s:
        stmt = select(Ticket).where(Ticket.tenant == slug)
        if status:
            stmt = stmt.where(Ticket.status == status)
        if ticket_type:
            stmt = stmt.where(Ticket.ticket_type == ticket_type)
        if assigned_to:
            stmt = stmt.where(Ticket.assigned_to == assigned_to)
        rows = s.execute(stmt.order_by(Ticket.id.desc()).limit(200)).scalars().all()
    if search:
        q = search.lower()
        rows = [r for r in rows if q in (r.summary or "").lower() or q in (r.ticket_number or "").lower()]
    return [_ticket_dict(r) for r in rows]


@router.get("/tickets/{ticket_id:int}")
def get_ticket_detail(ticket_id: int, user: User = _staff):
    slug = auth.get_user_company_slug(user)
    with db.get_session() as s:
        t = s.execute(select(Ticket).where(Ticket.id == ticket_id, Ticket.tenant == slug)).scalar_one_or_none()
        if not t:
            raise HTTPException(status_code=404, detail="Ticket not found")
        events = s.execute(
            select(TicketEvent)
            .where(TicketEvent.ticket_id == ticket_id, TicketEvent.company_id == user.company_id)
            .order_by(TicketEvent.created_at)
        ).scalars().all()
        return {
            **_ticket_dict(t),
            "events": [
                {
                    "id": e.id,
                    "actor": e.actor,
                    "event": e.event,
                    "from_status": e.from_status,
                    "to_status": e.to_status,
                    "note": e.note,
                    "created_at": e.created_at,
                }
                for e in events
            ],
        }


@router.patch("/tickets/{ticket_id:int}/status")
def update_ticket_status(ticket_id: int, body: StatusUpdateIn, user: User = _staff):
    slug = auth.get_user_company_slug(user)
    with db.get_session() as s:
        t = s.execute(select(Ticket).where(Ticket.id == ticket_id, Ticket.tenant == slug)).scalar_one_or_none()
        if not t:
            raise HTTPException(status_code=404, detail="Ticket not found")
        allowed = ALLOWED_TRANSITIONS.get(t.status, set())
        if body.status not in allowed:
            raise HTTPException(status_code=400, detail=f"Cannot transition from {t.status} to {body.status}")
        old = t.status
        t.status = body.status
        t.updated_at = time.time()
        s.add(
            TicketEvent(
                ticket_id=t.id,
                company_id=user.company_id,
                actor=user.id,
                event="status_changed",
                from_status=old,
                to_status=body.status,
                note=body.note,
            )
        )
        s.commit()
        return _ticket_dict(t)


@router.patch("/tickets/{ticket_id:int}/assign")
def assign_ticket(ticket_id: int, body: AssignIn, user: User = _staff):
    slug = auth.get_user_company_slug(user)
    with db.get_session() as s:
        t = s.execute(select(Ticket).where(Ticket.id == ticket_id, Ticket.tenant == slug)).scalar_one_or_none()
        if not t:
            raise HTTPException(status_code=404, detail="Ticket not found")
        target_user = s.execute(
            select(User).where(User.id == body.assigned_to, User.company_id == user.company_id)
        ).scalar_one_or_none()
        if not target_user:
            raise HTTPException(status_code=404, detail="Assignee not found in company")
        t.assigned_to = target_user.id
        t.updated_at = time.time()
        s.add(
            TicketEvent(
                ticket_id=t.id,
                company_id=user.company_id,
                actor=user.id,
                event="assigned",
                note=f"Assigned to {target_user.id}",
            )
        )
        s.commit()
        return _ticket_dict(t)


@router.post("/tickets/{ticket_id:int}/notes")
def add_ticket_note(ticket_id: int, body: NoteIn, user: User = _staff):
    slug = auth.get_user_company_slug(user)
    with db.get_session() as s:
        t = s.execute(select(Ticket).where(Ticket.id == ticket_id, Ticket.tenant == slug)).scalar_one_or_none()
        if not t:
            raise HTTPException(status_code=404, detail="Ticket not found")
        ev = TicketEvent(
            ticket_id=t.id,
            company_id=user.company_id,
            actor=user.id,
            event="note",
            note=body.note,
        )
        s.add(ev)
        s.commit()
        return {"ok": True, "event_id": ev.id}
