"""Phase 5 Group 7: delete-customer removes personal data, messages, and conversations."""
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app import auth, config, db, main, rate_limit, security
from app.models import Company, Conversation, Customer, Message, User


def test_delete_customer_removes_data(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "JWT_SECRET", "test-jwt-secret-key-at-least-32-characters-long")
    monkeypatch.setattr(config, "SECRETS_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
    monkeypatch.setattr(config, "ENABLE_EMAIL_POLLER", False)
    db.reconfigure(f"sqlite:///{(tmp_path / 'del.db').as_posix()}")
    db.init()
    rate_limit.reset_all()

    pw = "StrongPass!1234"
    with db.get_session() as s:
        comp = Company(slug="delco", name="Del Co", api_key_hash=security.hash_api_key("k"), status="active")
        s.add(comp)
        s.flush()
        admin = User(company_id=comp.id, email="a@del.com", password_hash=auth.hash_password(pw), role="company_admin", status="active")
        cust = Customer(company_id=comp.id, channel="whatsapp", external_id="923001112223", name="Ali")
        s.add_all([admin, cust])
        s.flush()
        s.add(Conversation(company_id=comp.id, customer_id=cust.id, channel="whatsapp"))
        s.add(Message(tenant="delco", customer="923001112223", channel="whatsapp", role="user", content="private"))
        s.commit()
        cust_id = cust.id

    client = TestClient(main.app)
    tok = client.post("/auth/login", json={"email": "a@del.com", "password": pw}).json()["access_token"]
    r = client.delete(f"/customers/{cust_id}", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200

    with db.get_session() as s:
        assert s.query(Customer).count() == 0
        assert s.query(Conversation).count() == 0
        assert s.query(Message).count() == 0
