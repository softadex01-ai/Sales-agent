"""Super admin platform routes: companies, plans, suspend/activate, usage."""
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select

from . import auth, config, db, schemas, security, tenants
from .models import Company, Invitation, Plan, UsageLog, User
from .schemas_phase1 import CompanyCreateIn, CompanyUpdateIn, InviteIn, PlanCreateIn

router = APIRouter(prefix="/admin", tags=["admin"])
_super = Depends(auth.require_role("super_admin"))


@router.get("/plans")
def list_plans(user: User = _super):
    with db.get_session() as s:
        rows = s.execute(select(Plan).order_by(Plan.name)).scalars().all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "max_messages_per_month": r.max_messages_per_month,
            "max_manuals": r.max_manuals,
            "max_team_seats": r.max_team_seats,
        }
        for r in rows
    ]


@router.post("/plans")
def create_plan(body: PlanCreateIn, user: User = _super):
    with db.get_session() as s:
        existing = s.execute(select(Plan).where(Plan.name == body.name)).scalar_one_or_none()
        if existing:
            raise HTTPException(status_code=409, detail="Plan name already exists")
        plan = Plan(
            name=body.name,
            max_messages_per_month=body.max_messages_per_month,
            max_manuals=body.max_manuals,
            max_team_seats=body.max_team_seats,
        )
        s.add(plan)
        s.commit()
        s.refresh(plan)
        return {
            "id": plan.id,
            "name": plan.name,
            "max_messages_per_month": plan.max_messages_per_month,
            "max_manuals": plan.max_manuals,
            "max_team_seats": plan.max_team_seats,
        }


@router.get("/companies")
def list_companies(user: User = _super):
    with db.get_session() as s:
        rows = s.execute(select(Company).order_by(Company.created_at.desc())).scalars().all()
    return [
        {
            "id": r.id,
            "slug": r.slug,
            "name": r.name,
            "status": r.status,
            "plan_id": r.plan_id,
            "daily_token_budget": r.daily_token_budget,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/companies")
def create_company(body: CompanyCreateIn, request: Request, user: User = _super):
    raw_api_key = security.generate_api_key()
    with db.get_session() as s:
        if s.execute(select(Company).where(Company.slug == body.slug)).scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Company slug already exists")
        comp = Company(
            slug=body.slug,
            name=body.name,
            plan_id=body.plan_id,
            api_key_hash=security.hash_api_key(raw_api_key),
            daily_token_budget=body.daily_token_budget,
            ticket_prefix=body.ticket_prefix.upper(),
            status="active",
        )
        s.add(comp)
        s.commit()
        s.refresh(comp)
        comp_id = comp.id
        comp_slug = comp.slug
        comp_name = comp.name
    tenants.clear_cache()
    auth.log_audit(
        "company_created",
        user_id=user.id,
        company_id=comp_id,
        target_type="company",
        target_id=comp_id,
        ip=auth.get_client_ip(request),
        meta={"slug": comp_slug},
    )
    return {
        "id": comp_id,
        "slug": comp_slug,
        "name": comp_name,
        "status": "active",
        "api_key": raw_api_key,
    }


@router.patch("/companies/{company_id}")
def update_company(company_id: str, body: CompanyUpdateIn, request: Request, user: User = _super):
    schemas.validate_id(company_id, "company_id")
    with db.get_session() as s:
        comp = s.get(Company, company_id)
        if not comp:
            raise HTTPException(status_code=404, detail="Company not found")
        if body.name is not None:
            comp.name = body.name
        if body.plan_id is not None:
            comp.plan_id = body.plan_id
        if body.daily_token_budget is not None:
            comp.daily_token_budget = body.daily_token_budget
        s.commit()
        res = {
            "id": comp.id,
            "slug": comp.slug,
            "name": comp.name,
            "status": comp.status,
            "plan_id": comp.plan_id,
            "daily_token_budget": comp.daily_token_budget,
        }
    tenants.clear_cache()
    auth.log_audit(
        "company_updated",
        user_id=user.id,
        company_id=company_id,
        target_type="company",
        target_id=company_id,
        ip=auth.get_client_ip(request),
    )
    return res


@router.post("/companies/{company_id}/suspend")
def suspend_company(company_id: str, request: Request, user: User = _super):
    schemas.validate_id(company_id, "company_id")
    with db.get_session() as s:
        comp = s.get(Company, company_id)
        if not comp:
            raise HTTPException(status_code=404, detail="Company not found")
        comp.status = "suspended"
        s.commit()
    tenants.clear_cache()
    auth.log_audit(
        "company_suspended",
        user_id=user.id,
        company_id=company_id,
        target_type="company",
        target_id=company_id,
        ip=auth.get_client_ip(request),
    )
    return {"id": company_id, "status": "suspended"}


@router.post("/companies/{company_id}/activate")
def activate_company(company_id: str, request: Request, user: User = _super):
    schemas.validate_id(company_id, "company_id")
    with db.get_session() as s:
        comp = s.get(Company, company_id)
        if not comp:
            raise HTTPException(status_code=404, detail="Company not found")
        comp.status = "active"
        s.commit()
    tenants.clear_cache()
    auth.log_audit(
        "company_activated",
        user_id=user.id,
        company_id=company_id,
        target_type="company",
        target_id=company_id,
        ip=auth.get_client_ip(request),
    )
    return {"id": company_id, "status": "active"}


@router.post("/companies/{company_id}/invite-admin")
def invite_company_admin(company_id: str, body: InviteIn, request: Request, user: User = _super):
    schemas.validate_id(company_id, "company_id")
    with db.get_session() as s:
        comp = s.get(Company, company_id)
        if not comp:
            raise HTTPException(status_code=404, detail="Company not found")
        raw_token = auth.generate_token()
        inv = Invitation(
            company_id=company_id,
            email=body.email.strip().lower(),
            role="company_admin",
            token_hash=auth.hash_token(raw_token),
            expires_at=time.time() + config.INVITE_EXPIRE_HOURS * 3600,
            created_by=user.id,
        )
        s.add(inv)
        s.commit()
        inv_id = inv.id
    auth.log_audit(
        "invite_created",
        user_id=user.id,
        company_id=company_id,
        target_type="invitation",
        target_id=inv_id,
        ip=auth.get_client_ip(request),
        meta={"role": "company_admin"},
    )
    return {"invitation_id": inv_id, "invite_token": raw_token}


@router.get("/usage")
def platform_usage(user: User = _super):
    with db.get_session() as s:
        rows = s.execute(
            select(
                UsageLog.tenant,
                func.coalesce(func.sum(UsageLog.total_tokens), 0).label("total_tokens"),
                func.count(UsageLog.id).label("calls"),
            ).group_by(UsageLog.tenant)
        ).all()
    return [{"tenant": r.tenant, "total_tokens": int(r.total_tokens), "calls": int(r.calls)} for r in rows]
