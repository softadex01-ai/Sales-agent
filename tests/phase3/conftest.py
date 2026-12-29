"""Shared fixtures for Phase 3 ticket, warranty, photo, and tool tests."""
import os
import sys

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import auth, config, db, main, rate_limit, security, tenants
from app.models import Company, Customer, Product, User

TEST_JWT = "test-jwt-secret-key-at-least-32-characters-long"


@pytest.fixture()
def p3(tmp_path, monkeypatch):
    db_file = tmp_path / "phase3.db"
    monkeypatch.setattr(config, "JWT_SECRET", TEST_JWT)
    monkeypatch.setattr(config, "API_KEY_PEPPER", "pepper-p3")
    monkeypatch.setattr(config, "SECRETS_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
    monkeypatch.setattr(config, "ENABLE_EMAIL_POLLER", False)
    monkeypatch.setattr(config, "RATE_LIMIT_IP_PER_MIN", 500)
    monkeypatch.setattr(config, "RATE_LIMIT_COMPANY_PER_MIN", 500)
    monkeypatch.setattr(config, "RATE_LIMIT_CUSTOMER_PER_MIN", 500)

    db.reconfigure(f"sqlite:///{db_file.as_posix()}")
    db.init()
    tenants.clear_cache()
    rate_limit.reconfigure()
    rate_limit.reset_all()

    pw = "StrongPass!1234"
    pw_hash = auth.hash_password(pw)

    with db.get_session() as s:
        comp_a = Company(
            slug="dawlance",
            name="Dawlance Demo",
            api_key_hash=security.hash_api_key("ka"),
            status="active",
            ticket_prefix="DAW",
        )
        comp_b = Company(
            slug="otherco",
            name="Other Co",
            api_key_hash=security.hash_api_key("kb"),
            status="active",
            ticket_prefix="OTH",
        )
        s.add_all([comp_a, comp_b])
        s.flush()

        prod_a = Product(company_id=comp_a.id, name="Inverter Fridge", model="INV-500", category="fridge", warranty_months=12)
        admin_a = User(company_id=comp_a.id, email="admin@daw.com", password_hash=pw_hash, role="company_admin", status="active")
        staff_a = User(company_id=comp_a.id, email="staff@daw.com", password_hash=pw_hash, role="team_member", status="active")
        cust_a = Customer(company_id=comp_a.id, channel="whatsapp", external_id="923001112223")
        cust_b = Customer(company_id=comp_b.id, channel="whatsapp", external_id="923009998887")
        s.add_all([prod_a, admin_a, staff_a, cust_a, cust_b])
        s.commit()

        ids = {
            "comp_a": comp_a.id,
            "comp_b": comp_b.id,
            "prod_a": prod_a.id,
            "admin_a": admin_a.id,
            "staff_a": staff_a.id,
            "cust_a": cust_a.id,
            "cust_b": cust_b.id,
        }

    client = TestClient(main.app, raise_server_exceptions=False)
    tok_a = client.post("/auth/login", json={"email": "admin@daw.com", "password": pw}).json()["access_token"]
    return {"client": client, "ids": ids, "h_a": {"Authorization": f"Bearer {tok_a}"}}
