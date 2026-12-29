"""Phase 1 Group 5: argon2 password storage, policy enforcement, no plain tokens in DB."""
from sqlalchemy import select

from app import db
from app.models import Invitation, User


def test_password_storage_and_policy(p1):
    client = p1["client"]
    with db.get_session() as s:
        u = s.execute(select(User).where(User.email == "admin@alpha.com")).scalar_one()
        assert p1["password"] not in u.password_hash
        assert u.password_hash.startswith("$argon2")

    # Invite a new user and verify short password is rejected (<10 chars)
    tok_a = p1["login_as"]("admin@alpha.com")["access_token"]
    inv = client.post(
        "/team/invite",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"email": "new@alpha.com", "role": "team_member"},
    )
    assert inv.status_code == 200
    raw_token = inv.json()["invite_token"]

    # Stored hashed in DB, never plain text
    with db.get_session() as s:
        rec = s.execute(select(Invitation).where(Invitation.email == "new@alpha.com")).scalar_one()
        assert rec.token_hash != raw_token

    # Short password rejected
    r_short = client.post("/auth/accept-invite", json={"token": raw_token, "password": "short"})
    assert r_short.status_code == 422

    # Valid password accepted
    r_ok = client.post("/auth/accept-invite", json={"token": raw_token, "password": "ValidLongPassword123"})
    assert r_ok.status_code == 200
