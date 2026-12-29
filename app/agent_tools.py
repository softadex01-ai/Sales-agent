"""Fixed allow-listed agent tools with Pydantic validation and server-injected tenant/customer ids."""
import json
import re
import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select

from . import db, warranty
from .models import Company, Customer, Notification, Ticket, TicketEvent

ALLOWED_TOOLS = {
    "search_packets",
    "get_customer",
    "save_customer_details",
    "save_product",
    "check_warranty",
    "create_ticket",
    "escalate_to_human",
}

_PHONE_PK_RE = re.compile(r"^(?:\+92|0092|0)?3\d{9}$")
_EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")


def validate_phone(value: str) -> bool:
    digits = re.sub(r"[\s\-()]", "", (value or "").strip())
    return bool(_PHONE_PK_RE.fullmatch(digits))


def validate_email(value: str) -> bool:
    if not value:
        return True
    return bool(_EMAIL_RE.fullmatch(value.strip()))


def validate_address(value: str) -> bool:
    cleaned = (value or "").strip()
    return 5 <= len(cleaned) <= 500


class SaveCustomerArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=2, max_length=200)
    phone: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, min_length=2, max_length=100)


class CreateTicketArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["warranty_claim", "paid_service", "installation_visit", "replacement_request", "escalation"]
    problem: str = Field(..., min_length=5, max_length=1000)
    steps_tried: list[str] = Field(default_factory=list, max_length=20)
    confirmed: bool = False


class CheckWarrantyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: str | None = Field(default=None, max_length=64)
    serial: str | None = Field(default=None, max_length=128)
    purchase_date: str | None = Field(default=None, max_length=32)


def next_ticket_number(company_id: str) -> str:
    with db.get_session() as s:
        comp = s.get(Company, company_id)
        if not comp:
            return f"TKT-{int(time.time())}"
        comp.ticket_counter = int(comp.ticket_counter or 0) + 1
        num = f"{comp.ticket_prefix}-{comp.ticket_counter:06d}"
        s.commit()
        return num


def execute_tool(company_id: str, customer_id: str, tool_name: str, args: dict) -> dict:
    """Execute an allow-listed tool strictly scoped to server-injected company_id & customer_id."""
    if tool_name not in ALLOWED_TOOLS:
        return {"ok": False, "error": "Tool not allowed"}
    if not isinstance(args, dict):
        return {"ok": False, "error": "Invalid arguments"}

    try:
        if tool_name == "get_customer":
            if args:
                raise ValueError("Unexpected arguments")
            with db.get_session() as s:
                c = s.execute(
                    select(Customer).where(Customer.id == customer_id, Customer.company_id == company_id)
                ).scalar_one_or_none()
                if not c:
                    return {"ok": False, "error": "Customer not found"}
                return {
                    "ok": True,
                    "customer": {
                        "name": c.name,
                        "phone": c.phone,
                        "email": c.email,
                        "address": c.address,
                        "city": c.city,
                    },
                }

        if tool_name == "save_customer_details":
            parsed = SaveCustomerArgs.model_validate(args)
            if parsed.phone is not None and not validate_phone(parsed.phone):
                return {"ok": False, "error": "Invalid phone number"}
            if parsed.email is not None and not validate_email(parsed.email):
                return {"ok": False, "error": "Invalid email address"}
            if parsed.address is not None and not validate_address(parsed.address):
                return {"ok": False, "error": "Invalid address"}
            with db.get_session() as s:
                c = s.execute(
                    select(Customer).where(Customer.id == customer_id, Customer.company_id == company_id)
                ).scalar_one_or_none()
                if not c:
                    return {"ok": False, "error": "Customer not found"}
                for field in ("name", "phone", "email", "address", "city"):
                    val = getattr(parsed, field)
                    if val is not None:
                        setattr(c, field, val.strip())
                s.commit()
            return {"ok": True}

        if tool_name == "check_warranty":
            parsed = CheckWarrantyArgs.model_validate(args)
            return {
                "ok": True,
                "warranty": warranty.check_warranty(company_id, parsed.product_id, parsed.serial, parsed.purchase_date),
            }

        if tool_name == "create_ticket":
            parsed = CreateTicketArgs.model_validate(args)
            if not parsed.confirmed:
                return {"ok": False, "error": "Customer confirmation is required before creating a ticket"}
            with db.get_session() as s:
                comp = s.get(Company, company_id)
                c = s.execute(
                    select(Customer).where(Customer.id == customer_id, Customer.company_id == company_id)
                ).scalar_one_or_none()
                if not comp or not c:
                    return {"ok": False, "error": "Company or customer not found"}
                if not (c.name and c.phone and c.address and c.city):
                    return {"ok": False, "error": "Missing required customer details (name, phone, address, city)"}
                comp_slug = comp.slug
                cust_ext = c.external_id
                cust_channel = c.channel
                cust_snapshot = (c.name, c.phone, c.email, c.address, c.city)

            tnum = next_ticket_number(company_id)
            with db.get_session() as s:
                t = Ticket(
                    ticket_number=tnum,
                    tenant=comp_slug,
                    customer=cust_ext,
                    channel=cust_channel,
                    ticket_type=parsed.type,
                    summary=parsed.problem[:200],
                    problem=parsed.problem,
                    steps_tried_json=json.dumps(parsed.steps_tried),
                    name=cust_snapshot[0],
                    phone=cust_snapshot[1],
                    email=cust_snapshot[2],
                    address=cust_snapshot[3],
                    city=cust_snapshot[4],
                    status="open",
                )
                s.add(t)
                s.flush()
                s.add(
                    TicketEvent(
                        ticket_id=t.id,
                        company_id=company_id,
                        actor="agent",
                        event="created",
                        to_status="open",
                        note=f"Created ticket {tnum}",
                    )
                )
                s.add(
                    Notification(
                        company_id=company_id,
                        ticket_id=t.id,
                        kind="ticket_created",
                        message=f"New ticket {tnum}: {parsed.type}",
                    )
                )
                s.commit()
                tid = t.id
            return {"ok": True, "ticket_id": tid, "ticket_number": tnum}

        return {"ok": True}
    except (ValidationError, ValueError):
        return {"ok": False, "error": "Invalid tool arguments"}
