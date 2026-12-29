"""Phase 5 Group 1: health/readiness endpoints and security headers check."""
import os
import sys

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import config, db, main, rate_limit


def test_health_ready_and_security_headers(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "JWT_SECRET", "test-jwt-secret-key-at-least-32-characters-long")
    monkeypatch.setattr(config, "SECRETS_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
    monkeypatch.setattr(config, "ENABLE_EMAIL_POLLER", False)
    db.reconfigure(f"sqlite:///{(tmp_path / 'p5_sec.db').as_posix()}")
    db.init()
    rate_limit.reset_all()

    client = TestClient(main.app)
    r_h = client.get("/health")
    assert r_h.status_code == 200
    assert r_h.headers.get("x-content-type-options") == "nosniff"
    assert r_h.headers.get("x-frame-options") == "DENY"

    r_r = client.get("/ready")
    assert r_r.status_code == 200
    assert r_r.json()["database"] == "ok"
