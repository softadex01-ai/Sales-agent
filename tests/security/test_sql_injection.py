"""Group 1: SQL injection attempts across message, customer_id, tenant_id, and path params."""
from sqlalchemy import inspect

from app import db

PAYLOADS = [
    "' OR 1=1 --",
    "\"; DROP TABLE messages; --",
    "admin'--",
    "' UNION SELECT * FROM companies --",
    "1; DELETE FROM tickets WHERE 1=1; --",
]


def test_sql_injection_rejected_or_safe(env):
    client = env["client"]
    key_a = env["key_a"]

    # Seed one real ticket for company-b to verify no extra rows leak
    db.create_ticket("company-b", "cust-b", "api", "BETA_SECRET_TICKET", "neutral")

    for payload in PAYLOADS:
        # In message body (allowed as text, must never execute SQL or leak)
        r = client.post(
            "/chat",
            headers={"X-API-Key": key_a},
            json={"tenant_id": "company-a", "customer_id": "cust-1", "message": payload},
        )
        assert r.status_code == 200
        assert "BETA_SECRET_TICKET" not in r.text
        assert "sqlite" not in r.text.lower()
        assert "syntax error" not in r.text.lower()

        # In customer_id (must be rejected by strict regex)
        r2 = client.post(
            "/chat",
            headers={"X-API-Key": key_a},
            json={"tenant_id": "company-a", "customer_id": payload, "message": "hello"},
        )
        assert r2.status_code == 422

        # In tenant_id body (must be rejected)
        r3 = client.post(
            "/chat",
            headers={"X-API-Key": key_a},
            json={"tenant_id": payload, "customer_id": "cust-1", "message": "hello"},
        )
        assert r3.status_code in (401, 422)

        # In path parameters
        r4 = client.get(f"/tickets/{payload}", headers={"X-API-Key": key_a})
        assert r4.status_code in (401, 404, 422)
        assert "BETA_SECRET_TICKET" not in r4.text

    # Confirm all tables still exist and company-b ticket is intact
    tables = set(inspect(db.engine).get_table_names())
    assert {"companies", "messages", "facts", "tickets", "usage_logs"}.issubset(tables)
    b_tickets = db.list_tickets("company-b")
    assert len(b_tickets) == 1
    assert b_tickets[0]["summary"] == "BETA_SECRET_TICKET"
