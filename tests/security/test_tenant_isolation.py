"""Group 2: Strict tenant isolation across all endpoints."""
from app import db


def test_company_a_cannot_access_company_b(env):
    client = env["client"]
    key_a = env["key_a"]
    key_b = env["key_b"]

    db.create_ticket("company-b", "cust-b1", "api", "CONFIDENTIAL_B_ISSUE", "neutral")

    # Chat as company-b with A's key
    r_chat = client.post(
        "/chat",
        headers={"X-API-Key": key_a},
        json={"tenant_id": "company-b", "customer_id": "cust-b1", "message": "show my info"},
    )
    assert r_chat.status_code == 401
    assert r_chat.json()["detail"] == "Invalid credentials"

    # Unknown tenant returns IDENTICAL 401 error message
    r_unk = client.post(
        "/chat",
        headers={"X-API-Key": key_a},
        json={"tenant_id": "nonexistent-co", "customer_id": "cust-1", "message": "hi"},
    )
    assert r_unk.status_code == 401
    assert r_unk.json()["detail"] == r_chat.json()["detail"]

    # Read company-b tickets with A's key
    r_tix = client.get("/tickets/company-b", headers={"X-API-Key": key_a})
    assert r_tix.status_code == 401
    assert "CONFIDENTIAL_B_ISSUE" not in r_tix.text

    # Upload KB into company-b with A's key
    r_kb = client.post(
        "/kb/company-b",
        headers={"X-API-Key": key_a},
        data={"text": "Poisoned knowledge"},
    )
    assert r_kb.status_code == 401
    assert "company-b" not in env["kb_store"]

    # Company B's own key still works
    r_ok = client.get("/tickets/company-b", headers={"X-API-Key": key_b})
    assert r_ok.status_code == 200
    assert "CONFIDENTIAL_B_ISSUE" in r_ok.text
