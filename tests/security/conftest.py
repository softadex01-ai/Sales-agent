"""Shared fixtures for Phase 0 security tests. Uses temp DB and fake LLM (no network)."""
import json
import os
import sys

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import config, db, kb, llm, main, memory, rate_limit, security, tenants
from app.models import Company

TEST_PEPPER = "test-pepper-value-phase0"
TEST_FERNET_KEY = Fernet.generate_key().decode("utf-8")


@pytest.fixture()
def env(tmp_path, monkeypatch):
    db_file = tmp_path / "test_support.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()

    monkeypatch.setattr(config, "API_KEY_PEPPER", TEST_PEPPER)
    monkeypatch.setattr(config, "SECRETS_ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(config, "UPLOAD_DIR", str(upload_dir))
    monkeypatch.setattr(config, "ENABLE_EMAIL_POLLER", False)
    monkeypatch.setattr(config, "WA_APP_SECRET", "")
    monkeypatch.setattr(config, "WA_VERIFY_TOKEN", "verify-tok-test")
    monkeypatch.setattr(config, "RATE_LIMIT_IP_PER_MIN", 300)
    monkeypatch.setattr(config, "RATE_LIMIT_COMPANY_PER_MIN", 300)
    monkeypatch.setattr(config, "RATE_LIMIT_CUSTOMER_PER_MIN", 300)

    db.reconfigure(f"sqlite:///{db_file.as_posix()}")
    db.init()
    tenants.clear_cache()
    rate_limit.reconfigure()
    rate_limit.reset_all()

    fake_llm_calls = []

    def fake_chat_json(messages, prefer=None, max_tokens=500, tenant_id=None, customer_id=None, max_calls=None):
        fake_llm_calls.append({"messages": messages, "tenant_id": tenant_id, "customer_id": customer_id})
        if tenant_id:
            db.log_usage(tenant_id, customer_id, "fake-model", 10, 5)
        return {
            "reply": "Aap ka sawal mil gaya, yeh madad hai.",
            "escalate": False,
            "sentiment": "neutral",
            "summary": "Customer inquiry",
        }

    kb_store: dict[str, list[str]] = {}

    def fake_kb_add(tenant_id, text, source="manual"):
        kb_store.setdefault(tenant_id, []).append(text)
        return 1

    def fake_kb_search(tenant_id, query, k=3):
        return kb_store.get(tenant_id, [])[:k]

    monkeypatch.setattr(llm, "chat_json", fake_chat_json)
    monkeypatch.setattr(kb, "add_text", fake_kb_add)
    monkeypatch.setattr(kb, "search", fake_kb_search)
    monkeypatch.setattr(memory, "remember", lambda *a, **kw: None)
    monkeypatch.setattr(memory, "recall", lambda *a, **kw: [])
    monkeypatch.setattr(memory, "maybe_update_facts", lambda *a, **kw: None)

    key_a = security.generate_api_key()
    key_b = security.generate_api_key()
    wa_secret_a = "wa-secret-company-a"

    with db.get_session() as s:
        s.add(
            Company(
                slug="company-a",
                name="Company Alpha",
                persona="Helpful agent",
                escalation_keywords=json.dumps(["legal", "refund"]),
                api_key_hash=security.hash_api_key(key_a),
                channel_secrets_encrypted=security.encrypt_secrets(
                    {"wa_token": "tok-a", "wa_app_secret": wa_secret_a}
                ),
                wa_phone_number_id="100001",
                plan="demo",
                status="active",
                daily_token_budget=50000,
            )
        )
        s.add(
            Company(
                slug="company-b",
                name="Company Beta",
                persona="Helpful beta agent",
                escalation_keywords=json.dumps(["consumer court"]),
                api_key_hash=security.hash_api_key(key_b),
                channel_secrets_encrypted=security.encrypt_secrets({}),
                wa_phone_number_id="200002",
                plan="demo",
                status="active",
                daily_token_budget=50000,
            )
        )
        s.commit()

    client = TestClient(main.app, raise_server_exceptions=False)
    return {
        "client": client,
        "key_a": key_a,
        "key_b": key_b,
        "wa_secret_a": wa_secret_a,
        "llm_calls": fake_llm_calls,
        "kb_store": kb_store,
        "db_file": db_file,
    }
