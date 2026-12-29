"""Auth routes: login, refresh, logout, accept-invite, forgot/reset password, /me."""
import logging
import time

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from sqlalchemy import select

from . import auth, config, db
from .models import Company, Invitation, PasswordResetToken, User
from .schemas_phase1 import (
    AcceptInviteIn,
    ForgotPasswordIn,
    LoginIn,
    RefreshIn,
    ResetPasswordIn,
)

router = APIRouter(prefix="/auth", tags=["auth"])
me_router = APIRouter(tags=["auth"])
log = logging.getLogger("auth")


def _set_refresh_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        key="refresh_token",
        value=raw_token,
        httponly=True,
        secure=config.ENV == "production",
        samesite="lax",
        max_age=config.JWT_REFRESH_DAYS * 86400,
        path="/auth",
    )


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response):
    ip = auth.get_client_ip(request)
    email = body.email.strip().lower()
    now = time.time()

    with db.get_session() as s:
        user = s.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if not user:
            auth.dummy_verify()
            auth.log_audit("login_failed", ip=ip, meta={"reason": "unknown"})
            raise HTTPException(status_code=401, detail=auth.GENERIC_LOGIN_ERROR)

        if user.locked_until and user.locked_until > now:
            auth.log_audit("login_failed", user_id=user.id, company_id=user.company_id, ip=ip, meta={"reason": "locked"})
            raise HTTPException(status_code=423, detail="Account temporarily locked")

        if user.status != "active":
            auth.dummy_verify()
            auth.log_audit("login_failed", user_id=user.id, company_id=user.company_id, ip=ip, meta={"reason": "inactive"})
            raise HTTPException(status_code=401, detail=auth.GENERIC_LOGIN_ERROR)

        if not auth.verify_password(body.password, user.password_hash):
            user.failed_logins = int(user.failed_logins or 0) + 1
            if user.failed_logins >= config.LOGIN_LOCKOUT_THRESHOLD:
                user.locked_until = now + config.LOGIN_LOCKOUT_MINUTES * 60
            s.commit()
            auth.log_audit("login_failed", user_id=user.id, company_id=user.company_id, ip=ip, meta={"reason": "bad_password"})
            raise HTTPException(status_code=401, detail=auth.GENERIC_LOGIN_ERROR)

        if user.company_id:
            comp = s.get(Company, user.company_id)
            if not comp or comp.status != "active":
                auth.log_audit("login_failed", user_id=user.id, company_id=user.company_id, ip=ip, meta={"reason": "suspended"})
                raise HTTPException(status_code=403, detail=auth.SUSPENDED_ERROR)

        user.failed_logins = 0
        user.locked_until = None
        user.last_login_at = now
        s.commit()
        s.expunge(user)

    access_token = auth.create_access_token(user, now=now)
    refresh_token = auth.issue_refresh_token(user.id, user_agent=request.headers.get("user-agent", ""), now=now)
    _set_refresh_cookie(response, refresh_token)
    auth.log_audit("login_success", user_id=user.id, company_id=user.company_id, ip=ip)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": config.JWT_ACCESS_MINUTES * 60,
        "user": {
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "company_id": user.company_id,
        },
    }


@router.post("/refresh")
def refresh(
    request: Request,
    response: Response,
    body: RefreshIn | None = None,
    refresh_cookie: str | None = Cookie(None, alias="refresh_token"),
):
    raw = (body.refresh_token if body and body.refresh_token else None) or refresh_cookie
    if not raw:
        raise HTTPException(status_code=401, detail="Refresh token required")
    user, new_refresh = auth.rotate_refresh_token(raw, user_agent=request.headers.get("user-agent", ""))
    access_token = auth.create_access_token(user)
    _set_refresh_cookie(response, new_refresh)
    return {
        "access_token": access_token,
        "refresh_token": new_refresh,
        "token_type": "bearer",
        "expires_in": config.JWT_ACCESS_MINUTES * 60,
    }


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    body: RefreshIn | None = None,
    refresh_cookie: str | None = Cookie(None, alias="refresh_token"),
):
    raw = (body.refresh_token if body and body.refresh_token else None) or refresh_cookie
    if raw:
        auth.revoke_refresh_token(raw)
    response.delete_cookie("refresh_token", path="/auth")
    auth.log_audit("logout", ip=auth.get_client_ip(request))
    return {"ok": True}


@router.post("/accept-invite")
def accept_invite(body: AcceptInviteIn, request: Request):
    auth.validate_password_policy(body.password)
    th = auth.hash_token(body.token)
    now = time.time()
    with db.get_session() as s:
        inv = s.execute(select(Invitation).where(Invitation.token_hash == th)).scalar_one_or_none()
        if not inv or inv.used_at is not None or inv.expires_at < now:
            raise HTTPException(status_code=400, detail="Invalid or expired invitation")

        email = inv.email.lower()
        existing = s.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if existing:
            existing.password_hash = auth.hash_password(body.password)
            existing.status = "active"
            user_id = existing.id
        else:
            u = User(
                company_id=inv.company_id,
                email=email,
                password_hash=auth.hash_password(body.password),
                role=inv.role,
                status="active",
                created_at=now,
            )
            s.add(u)
            s.flush()
            user_id = u.id
        inv.used_at = now
        company_id = inv.company_id
        s.commit()

    auth.log_audit(
        "invite_accepted",
        user_id=user_id,
        company_id=company_id,
        target_type="user",
        target_id=user_id,
        ip=auth.get_client_ip(request),
    )
    return {"ok": True, "user_id": user_id}


@router.post("/forgot-password")
def forgot_password(body: ForgotPasswordIn, request: Request):
    email = body.email.strip().lower()
    now = time.time()
    with db.get_session() as s:
        user = s.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if user and user.status == "active":
            raw = auth.generate_token()
            s.add(
                PasswordResetToken(
                    user_id=user.id,
                    token_hash=auth.hash_token(raw),
                    expires_at=now + config.RESET_TOKEN_EXPIRE_MINUTES * 60,
                    created_at=now,
                )
            )
            s.commit()
            if config.ENV != "production":
                log.info("password reset issued for user_id=%s", user.id)
    return {"ok": True, "message": "If the email exists, a reset link has been sent."}


@router.post("/reset-password")
def reset_password(body: ResetPasswordIn, request: Request):
    auth.validate_password_policy(body.password)
    th = auth.hash_token(body.token)
    now = time.time()
    with db.get_session() as s:
        rec = s.execute(select(PasswordResetToken).where(PasswordResetToken.token_hash == th)).scalar_one_or_none()
        if not rec or rec.used_at is not None or rec.expires_at < now:
            raise HTTPException(status_code=400, detail="Invalid or expired reset token")
        user = s.get(User, rec.user_id)
        if not user:
            raise HTTPException(status_code=400, detail="Invalid reset token")
        user.password_hash = auth.hash_password(body.password)
        user.failed_logins = 0
        user.locked_until = None
        rec.used_at = now
        user_id = user.id
        company_id = user.company_id
        s.commit()

    auth.log_audit("password_reset", user_id=user_id, company_id=company_id, ip=auth.get_client_ip(request))
    return {"ok": True}


@me_router.get("/me")
def get_me(user: User = Depends(auth.current_user)):
    company_slug = None
    if user.company_id:
        with db.get_session() as s:
            comp = s.get(Company, user.company_id)
            company_slug = comp.slug if comp else None
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "company_id": user.company_id,
        "company_slug": company_slug,
    }
