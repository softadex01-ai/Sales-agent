"""Phase 1 Group 1: login, generic errors, lockout, refresh rotation, reuse revocation, logout."""
import time

from sqlalchemy import select

from app import db
from app.models import User


def test_login_lockout_and_refresh_rotation(p1):
    client = p1["client"]
    pw = p1["password"]

    # Wrong password and unknown email produce identical 401 message
    r_bad_pw = client.post("/auth/login", json={"email": "admin@alpha.com", "password": "WrongPassword1!"})
    r_bad_em = client.post("/auth/login", json={"email": "nobody@alpha.com", "password": "WrongPassword1!"})
    assert r_bad_pw.status_code == 401
    assert r_bad_em.status_code == 401
    assert r_bad_pw.json()["detail"] == r_bad_em.json()["detail"]

    # 4 more failures trigger lockout (total 5)
    for _ in range(4):
        r = client.post("/auth/login", json={"email": "admin@alpha.com", "password": "WrongPassword1!"})
        assert r.status_code == 401

    # Locked even with correct password
    r_locked = client.post("/auth/login", json={"email": "admin@alpha.com", "password": pw})
    assert r_locked.status_code == 423

    # Advance lock expiry into the past (fake clock)
    with db.get_session() as s:
        u = s.execute(select(User).where(User.email == "admin@alpha.com")).scalar_one()
        u.locked_until = time.time() - 10
        s.commit()

    # Now login succeeds
    data = p1["login_as"]("admin@alpha.com")
    r1 = data["refresh_token"]

    # Refresh rotation works
    rot = client.post("/auth/refresh", json={"refresh_token": r1})
    assert rot.status_code == 200
    r2 = rot.json()["refresh_token"]
    assert r2 != r1

    # Reusing r1 revokes the entire family (including r2!)
    reuse = client.post("/auth/refresh", json={"refresh_token": r1})
    assert reuse.status_code == 401
    after_reuse = client.post("/auth/refresh", json={"refresh_token": r2})
    assert after_reuse.status_code == 401

    # Logout revokes refresh token
    fresh = p1["login_as"]("admin@alpha.com")
    r3 = fresh["refresh_token"]
    out = client.post("/auth/logout", json={"refresh_token": r3})
    assert out.status_code == 200
    assert client.post("/auth/refresh", json={"refresh_token": r3}).status_code == 401
