"""Shared fixtures for Phase 4 channels, dashboard, takeover, and analytics tests."""
import os
import sys

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import auth, config, db, main, rate_limit, security, tenants
from app.channels import base
from app.models import Company, Conversation, Customer, Product, Ticket, UsageLog, User

TEST_JWT = "test-jwt-secret-key-at-least-32-characters-long"


@pytest.fixture()
def p4(tmp_path, monkeypatch):
    db_file = tmp_path / "phase4.db"
    up_dir = tmp_path / "uploads"
    up_dir.mkdir()

    monkeypatch.setattr(config, "JWT_SECRET", TEST_JWT)
    monkeypatch.setattr(config, "API_KEY_PEPPER", "pepper-p4")
    monkeypatch.setattr(config, "SECRETS_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
    monkeypatch.setattr(config, "UPLOAD_DIR", str(up_dir))
    monkeypatch.setattr(config, "ENABLE_EMAIL_POLLER", False)
    monkeypatch.setattr(config, "RATE_LIMIT_IP_PER_MIN", 500)
    monkeypatch.setattr(config, "RATE_LIMIT_COMPANY_PER_MIN", 500)
    monkeypatch.setattr(config, "RATE_LIMIT_CUSTOMER_PER_MIN", 500)

    db.reconfigure(f"sqlite:///{db_file.as_posix()}")
    db.init()
    tenants.clear_cache()
    base.clear_seen_messages()
    rate_limit.reconfigure()
    rate_limit.reset_all()

    pw = "StrongPass!1234"
    pw_hash = auth.hash_password(pw)

    with db.get_session() as s:
        comp_a = Company(
            slug="alpha",
            name="Alpha Co",
            api_key_hash=security.hash_api_key("ka"),
            channel_secrets_encrypted=security.encrypt_secrets({"wa_app_secret": "wa-sec-a", "wa_token": "tok-a"}),
            wa_phone_number_id="555001",
            status="active",
        )
        comp_b = Company(slug="beta", name="Beta Co", api_key_hash=security.hash_api_key("kb"), status="active")
        s.add_all([comp_a, comp_b])
        s.flush()

        prod_a = Product(company_id=comp_a.id, name="Fridge X", model="FX-1", warranty_months=24)
        admin_a = User(company_id=comp_a.id, email="admin@alpha.com", password_hash=pw_hash, role="company_admin", status="active")
        member_a = User(company_id=comp_a.id, email="staff@alpha.com", password_hash=pw_hash, role="team_member", status="active")
        admin_b = User(company_id=comp_b.id, email="admin@beta.com", password_hash=pw_hash, role="company_admin", status="active")
        cust_a = Customer(company_id=comp_a.id, channel="whatsapp", external_id="923001112223", name="Ali")
        s.add_all([prod_a, admin_a, member_a, admin_b, cust_a])
        s.flush()

        conv1 = Conversation(company_id=comp_a.id, customer_id=cust_a.id, channel="whatsapp", mode="agent", escalated=False)
        conv2 = Conversation(company_id=comp_a.id, customer_id=cust_a.id, channel="email", mode="agent", escalated=True)
        t1 = Ticket(tenant="alpha", customer="923001112223", channel="whatsapp", summary="issue 1", status="open")
        u1 = UsageLog(tenant="alpha", customer="923001112223", model="fake", prompt_tokens=100, completion_tokens=50, total_tokens=150)
        s.add_all([conv1, conv2, t1, u1])
        s.commit()

        ids = {
            "comp_a": comp_a.id,
            "comp_b": comp_b.id,
            "prod_a": prod_a.id,
            "cust_a": cust_a.id,
            "conv1": conv1.id,
            "conv2": conv2.id,
        }

    client = TestClient(main.app, raise_server_exceptions=False)
    tok_a = client.post("/auth/login", json={"email": "admin@alpha.com", "password": pw}).json()["access_token"]
    tok_m = client.post("/auth/login", json={"email": "staff@alpha.com", "password": pw}).json()["access_token"]
    tok_b = client.post("/auth/login", json={"email": "admin@beta.com", "password": pw}).json()["access_token"]

    return {
        "client": client,
        "ids": ids,
        "h_a": {"Authorization": f"Bearer {tok_a}"},
        "h_m": {"Authorization": f"Bearer {tok_m}"},
        "h_b": {"Authorization": f"Bearer {tok_b}"},
        "root": ROOT,
    }
