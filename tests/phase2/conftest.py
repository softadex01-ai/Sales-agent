"""Shared fixtures for Phase 2 manual ingestion and agent pipeline tests."""
import os
import sys

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import auth, config, db, main, rate_limit, security, tenants
from app.models import Company, Product, User

TEST_JWT = "test-jwt-secret-key-at-least-32-characters-long"


@pytest.fixture()
def p2(tmp_path, monkeypatch):
    db_file = tmp_path / "phase2.db"
    up_dir = tmp_path / "uploads"
    up_dir.mkdir()

    monkeypatch.setattr(config, "JWT_SECRET", TEST_JWT)
    monkeypatch.setattr(config, "API_KEY_PEPPER", "pepper-p2")
    monkeypatch.setattr(config, "SECRETS_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
    monkeypatch.setattr(config, "UPLOAD_DIR", str(up_dir))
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
        comp_a = Company(slug="alpha", name="Alpha Appliances", api_key_hash=security.hash_api_key("k1"), status="active")
        comp_b = Company(slug="beta", name="Beta Electronics", api_key_hash=security.hash_api_key("k2"), status="active")
        s.add_all([comp_a, comp_b])
        s.flush()

        prod_a = Product(company_id=comp_a.id, name="FrostCool Pro", model="FC-500", category="fridge", warranty_months=120)
        prod_b = Product(company_id=comp_b.id, name="VisionLED 55", model="VL-55", category="tv", warranty_months=24)
        admin_a = User(company_id=comp_a.id, email="admin@alpha.com", password_hash=pw_hash, role="company_admin", status="active")
        admin_b = User(company_id=comp_b.id, email="admin@beta.com", password_hash=pw_hash, role="company_admin", status="active")
        s.add_all([prod_a, prod_b, admin_a, admin_b])
        s.commit()

        ids = {"comp_a": comp_a.id, "comp_b": comp_b.id, "prod_a": prod_a.id, "prod_b": prod_b.id}

    client = TestClient(main.app, raise_server_exceptions=False)
    tok_a = client.post("/auth/login", json={"email": "admin@alpha.com", "password": pw}).json()["access_token"]
    tok_b = client.post("/auth/login", json={"email": "admin@beta.com", "password": pw}).json()["access_token"]

    return {
        "client": client,
        "ids": ids,
        "tok_a": tok_a,
        "tok_b": tok_b,
        "h_a": {"Authorization": f"Bearer {tok_a}"},
        "h_b": {"Authorization": f"Bearer {tok_b}"},
        "up_dir": up_dir,
        "root": ROOT,
    }
