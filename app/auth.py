"""Authentication & authorisation: Argon2 passwords, JWT access tokens, rotating refresh tokens."""
import hashlib
import json
import logging
import secrets
import time
import uuid

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import select, update

from . import config, db
from .models import AuditLog, Company, RefreshToken, User

log = logging.getLogger("auth")
_ph = PasswordHasher()
_FORBIDDEN_META_KEYS = {"password", "password_hash", "token", "secret", "api_key", "api_key_hash", "refresh_token", "access_token"}

GENERIC_LOGIN_ERROR = "Invalid email or password"
SUSPENDED_ERROR = "Company account is suspended"

# Precomputed dummy hash so unknown-email login checks take similar time to real accounts
_DUMMY_HASH = _ph.hash("dummy-password-for-timing-equalization")


def validate_jwt_secret() -> str:
    secret = config.JWT_SECRET
    if not secret or len(secret) < 32:
        raise RuntimeError("JWT_SECRET must be configured and at least 32 characters long")
    return secret


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        return _ph.verify(stored_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def dummy_verify() -> None:
    try:
        _ph.verify(_DUMMY_HASH, "wrong-password-dummy")
    except (VerifyMismatchError, InvalidHashError):
        pass


def validate_password_policy(password: str) -> None:
    if not password or len(password) < config.PASSWORD_MIN_LENGTH:
        raise HTTPException(
            status_code=422,
            detail=f"Password must be at least {config.PASSWORD_MIN_LENGTH} characters long",
        )


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def create_access_token(user: User, now: float | None = None) -> str:
    secret = validate_jwt_secret()
    iat = int(now if now is not None else time.time())
    exp = iat + config.JWT_ACCESS_MINUTES * 60
    payload = {
        "sub": user.id,
        "role": user.role,
        "company_id": user.company_id,
        "jti": uuid.uuid4().hex,
        "iat": iat,
        "exp": exp,
    }
    return jwt.encode(payload, secret, algorithm=config.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    secret = validate_jwt_secret()
    try:
        return jwt.decode(token, secret, algorithms=[config.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")


def issue_refresh_token(user_id: str, family_id: str | None = None, user_agent: str = "", now: float | None = None) -> str:
    ts = now if now is not None else time.time()
    raw = generate_token()
    fam = family_id or uuid.uuid4().hex
    with db.get_session() as s:
        s.add(
            RefreshToken(
                user_id=user_id,
                family_id=fam,
                token_hash=hash_token(raw),
                expires_at=ts + config.JWT_REFRESH_DAYS * 86400,
                user_agent=(user_agent or "")[:255],
                created_at=ts,
            )
        )
        s.commit()
    return raw


def revoke_token_family(family_id: str, now: float | None = None) -> None:
    ts = now if now is not None else time.time()
    with db.get_session() as s:
        s.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=ts)
        )
        s.commit()


def rotate_refresh_token(raw_token: str, user_agent: str = "", now: float | None = None) -> tuple[User, str]:
    ts = now if now is not None else time.time()
    th = hash_token(raw_token)
    with db.get_session() as s:
        rec = s.execute(select(RefreshToken).where(RefreshToken.token_hash == th)).scalar_one_or_none()
        if not rec:
            raise HTTPException(status_code=401, detail="Invalid refresh token")
        if rec.revoked_at is not None:
            # Reuse detected: revoke entire family
            s.execute(
                update(RefreshToken)
                .where(RefreshToken.family_id == rec.family_id, RefreshToken.revoked_at.is_(None))
                .values(revoked_at=ts)
            )
            s.commit()
            raise HTTPException(status_code=401, detail="Refresh token reuse detected")
        if rec.expires_at < ts:
            raise HTTPException(status_code=401, detail="Refresh token expired")
        user = s.get(User, rec.user_id)
        if not user or user.status != "active":
            raise HTTPException(status_code=401, detail="Account inactive")
        if user.company_id:
            comp = s.get(Company, user.company_id)
            if not comp or comp.status != "active":
                raise HTTPException(status_code=403, detail=SUSPENDED_ERROR)

        rec.revoked_at = ts
        new_raw = generate_token()
        s.add(
            RefreshToken(
                user_id=user.id,
                family_id=rec.family_id,
                token_hash=hash_token(new_raw),
                expires_at=ts + config.JWT_REFRESH_DAYS * 86400,
                user_agent=(user_agent or "")[:255],
                created_at=ts,
            )
        )
        s.commit()
        s.expunge(user)
        return user, new_raw


def revoke_refresh_token(raw_token: str, now: float | None = None) -> None:
    ts = now if now is not None else time.time()
    th = hash_token(raw_token)
    with db.get_session() as s:
        rec = s.execute(select(RefreshToken).where(RefreshToken.token_hash == th)).scalar_one_or_none()
        if rec and rec.revoked_at is None:
            rec.revoked_at = ts
            s.commit()


def _sanitize_meta(meta: dict | None) -> str:
    if not meta:
        return "{}"
    clean = {}
    for k, v in meta.items():
        if str(k).lower() in _FORBIDDEN_META_KEYS:
            continue
        clean[str(k)] = v if isinstance(v, (str, int, float, bool, type(None))) else str(v)[:200]
    return json.dumps(clean)


def log_audit(
    action: str,
    user_id: str | None = None,
    company_id: str | None = None,
    target_type: str = "",
    target_id: str = "",
    ip: str = "",
    meta: dict | None = None,
) -> None:
    with db.get_session() as s:
        s.add(
            AuditLog(
                company_id=company_id,
                user_id=user_id,
                action=action,
                target_type=target_type,
                target_id=str(target_id),
                ip=ip,
                meta=_sanitize_meta(meta),
                created_at=time.time(),
            )
        )
        s.commit()


def get_client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def current_user(authorization: str | None = Header(None)) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    token = authorization[7:].strip()
    payload = decode_access_token(token)
    uid = payload.get("sub")
    if not uid:
        raise HTTPException(status_code=401, detail="Invalid token")
    with db.get_session() as s:
        user = s.get(User, uid)
        if not user or user.status != "active":
            raise HTTPException(status_code=401, detail="Account inactive")
        if user.company_id:
            comp = s.get(Company, user.company_id)
            if not comp or comp.status != "active":
                raise HTTPException(status_code=403, detail=SUSPENDED_ERROR)
        s.expunge(user)
        return user


def require_role(*roles: str):
    def _dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user

    return _dep


def get_user_company_slug(user: User) -> str:
    if not user.company_id:
        raise HTTPException(status_code=403, detail="No company bound to user")
    with db.get_session() as s:
        comp = s.get(Company, user.company_id)
        if not comp:
            raise HTTPException(status_code=404, detail="Company not found")
        if comp.status != "active":
            raise HTTPException(status_code=403, detail=SUSPENDED_ERROR)
        return comp.slug
