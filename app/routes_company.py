"""Company admin routes: team, invites, settings, audit logs, API key rotation."""
import json
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select

from . import auth, config, db, schemas, security, tenants
from .models import AuditLog, Company, Invitation, User
from .schemas_phase1 import InviteIn, SettingsUpdateIn, TeamUpdateIn

router = APIRouter(tags=["company"])
_admin = Depends(auth.require_role("company_admin"))


@router.get("/team")
def list_team(user: User = _admin):
    with db.get_session() as s:
        rows = s.execute(
            select(User).where(User.company_id == user.company_id).order_by(User.created_at)
        ).scalars().all()
    return [
        {
            "id": r.id,
            "email": r.email,
            "role": r.role,
            "status": r.status,
            "last_login_at": r.last_login_at,
        }
        for r in rows
    ]


@router.post("/team/invite")
def invite_team_member(body: InviteIn, request: Request, user: User = _admin):
    raw_token = auth.generate_token()
    with db.get_session() as s:
        inv = Invitation(
            company_id=user.company_id,
            email=body.email.strip().lower(),
            role=body.role,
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
        company_id=user.company_id,
        target_type="invitation",
        target_id=inv_id,
        ip=auth.get_client_ip(request),
        meta={"role": body.role},
    )
    return {"invitation_id": inv_id, "invite_token": raw_token}


@router.patch("/team/{target_user_id}")
def update_team_member(target_user_id: str, body: TeamUpdateIn, request: Request, user: User = _admin):
    schemas.validate_id(target_user_id, "user_id")
    with db.get_session() as s:
        target = s.execute(
            select(User).where(User.id == target_user_id, User.company_id == user.company_id)
        ).scalar_one_or_none()
        if not target:
            raise HTTPException(status_code=404, detail="User not found")
        action = "role_changed"
        if body.role is not None:
            target.role = body.role
        if body.status is not None:
            target.status = body.status
            if body.status == "disabled":
                action = "user_disabled"
        s.commit()
        res = {"id": target.id, "email": target.email, "role": target.role, "status": target.status}
    auth.log_audit(
        action,
        user_id=user.id,
        company_id=user.company_id,
        target_type="user",
        target_id=target_user_id,
        ip=auth.get_client_ip(request),
        meta={"role": body.role, "status": body.status},
    )
    return res


@router.get("/settings")
def get_settings(user: User = _admin):
    with db.get_session() as s:
        comp = s.get(Company, user.company_id)
        if not comp:
            raise HTTPException(status_code=404, detail="Company not found")
        try:
            keywords = json.loads(comp.escalation_keywords) if comp.escalation_keywords else []
        except ValueError:
            keywords = []
        return {
            "id": comp.id,
            "slug": comp.slug,
            "name": comp.name,
            "persona": comp.persona,
            "escalation_keywords": keywords,
            "daily_token_budget": comp.daily_token_budget,
            "status": comp.status,
        }


@router.patch("/settings")
def update_settings(body: SettingsUpdateIn, request: Request, user: User = _admin):
    with db.get_session() as s:
        comp = s.get(Company, user.company_id)
        if not comp:
            raise HTTPException(status_code=404, detail="Company not found")
        if body.name is not None:
            comp.name = body.name
        if body.persona is not None:
            comp.persona = body.persona
        if body.escalation_keywords is not None:
            comp.escalation_keywords = json.dumps([str(k)[:64] for k in body.escalation_keywords[:50]])
        s.commit()
        res = {
            "id": comp.id,
            "slug": comp.slug,
            "name": comp.name,
            "persona": comp.persona,
            "escalation_keywords": json.loads(comp.escalation_keywords),
        }
    tenants.clear_cache()
    auth.log_audit(
        "settings_updated",
        user_id=user.id,
        company_id=user.company_id,
        target_type="company",
        target_id=user.company_id,
        ip=auth.get_client_ip(request),
    )
    return res


@router.post("/settings/rotate-api-key")
def rotate_api_key(request: Request, user: User = _admin):
    new_key = security.generate_api_key()
    with db.get_session() as s:
        comp = s.get(Company, user.company_id)
        if not comp:
            raise HTTPException(status_code=404, detail="Company not found")
        comp.api_key_hash = security.hash_api_key(new_key)
        s.commit()
    tenants.clear_cache()
    auth.log_audit(
        "api_key_rotated",
        user_id=user.id,
        company_id=user.company_id,
        target_type="company",
        target_id=user.company_id,
        ip=auth.get_client_ip(request),
    )
    return {"api_key": new_key}


@router.get("/audit-logs")
def list_audit_logs(user: User = _admin):
    with db.get_session() as s:
        rows = s.execute(
            select(AuditLog)
            .where(AuditLog.company_id == user.company_id)
            .order_by(AuditLog.created_at.desc())
            .limit(200)
        ).scalars().all()
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "action": r.action,
            "target_type": r.target_type,
            "target_id": r.target_id,
            "ip": r.ip,
            "meta": r.meta,
            "created_at": r.created_at,
        }
        for r in rows
    ]
