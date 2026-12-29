"""Shared fixtures for Phase 1 auth/RBAC/isolation tests."""
import json
import os
import sys

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import auth, config, db, main, rate_limit, security, tenants
from app.models import Company, Plan, User

TEST_JWT_SECRET = "test-jwt-secret-key-at-least-32-characters-long"
TEST_PEPPER = "test-pepper-phase1"
TEST_FERNET = Fernet.generate_key().decode("utf-8")


@pytest.fixture()
def p1(tmp_path, monkeypatch):
    db_file = tmp_path / "phase1.db"
    monkeypatch.setattr(config, "JWT_SECRET", TEST_JWT_SECRET)
    monkeypatch.setattr(config, "API_KEY_PEPPER", TEST_PEPPER)
    monkeypatch.setattr(config, "SECRETS_ENCRYPTION_KEY", TEST_FERNET)
    monkeypatch.setattr(config, "ENABLE_EMAIL_POLLER", False)
    monkeypatch.setattr(config, "RATE_LIMIT_IP_PER_MIN", 500)
    monkeypatch.setattr(config, "RATE_LIMIT_COMPANY_PER_MIN", 500)
    monkeypatch.setattr(config, "RATE_LIMIT_CUSTOMER_PER_MIN", 500)

    db.reconfigure(f"sqlite:///{db_file.as_posix()}")
    db.init()
    tenants.clear_cache()
    rate_limit.reconfigure()
    rate_limit.reset_all()

    key_a = security.generate_api_key()
    key_b = security.generate_api_key()
    pw = "StrongPass!1234"
    pw_hash = auth.hash_password(pw)

    with db.get_session() as s:
        plan = Plan(name="starter", max_messages_per_month=2000, max_manuals=5, max_team_seats=5)
        s.add(plan)
        s.flush()

        comp_a = Company(
            slug="alpha",
            name="Alpha Co",
            api_key_hash=security.hash_api_key(key_a),
            plan_id=plan.id,
            status="active",
            escalation_keywords=json.dumps(["legal"]),
            ticket_prefix="ALP",
        )
        comp_b = Company(
            slug="beta",
            name="Beta Co",
            api_key_hash=security.hash_api_key(key_b),
            plan_id=plan.id,
            status="active",
            escalation_keywords=json.dumps(["refund"]),
            ticket_prefix="BET",
        )
        s.add_all([comp_a, comp_b])
        s.flush()

        super_u = User(company_id=None, email="super@test.com", password_hash=pw_hash, role="super_admin", status="active")
        admin_a = User(company_id=comp_a.id, email="admin@alpha.com", password_hash=pw_hash, role="company_admin", status="active")
        member_a = User(company_id=comp_a.id, email="member@alpha.com", password_hash=pw_hash, role="team_member", status="active")
        admin_b = User(company_id=comp_b.id, email="admin@beta.com", password_hash=pw_hash, role="company_admin", status="active")
        s.add_all([super_u, admin_a, member_a, admin_b])
        s.commit()

        ids = {
            "comp_a": comp_a.id,
            "comp_b": comp_b.id,
            "super": super_u.id,
            "admin_a": admin_a.id,
            "member_a": member_a.id,
            "admin_b": admin_b.id,
        }

    client = TestClient(main.app, raise_server_exceptions=False)

    def login_as(email: str, password: str = pw) -> dict:
        r = client.post("/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        return r.json()

    return {
        "client": client,
        "password": pw,
        "key_a": key_a,
        "key_b": key_b,
        "ids": ids,
        "db_file": db_file,
        "login_as": login_as,
    }
