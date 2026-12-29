"""Group 6: Rate limits (IP, company, customer) and daily token budget hard stop."""
from sqlalchemy import select

from app import agent, config, db, rate_limit, tenants
from app.models import Company


def test_customer_and_company_and_ip_rate_limits(env, monkeypatch):
    client = env["client"]
    headers = {"X-API-Key": env["key_a"]}

    # Customer rate limit: 2/min
    monkeypatch.setattr(config, "RATE_LIMIT_IP_PER_MIN", 100)
    monkeypatch.setattr(config, "RATE_LIMIT_COMPANY_PER_MIN", 100)
    monkeypatch.setattr(config, "RATE_LIMIT_CUSTOMER_PER_MIN", 2)
    rate_limit.reconfigure()

    for _ in range(2):
        r = client.post("/chat", headers=headers, json={"tenant_id": "company-a", "customer_id": "c1", "message": "hi"})
        assert r.status_code == 200
    r_lim = client.post("/chat", headers=headers, json={"tenant_id": "company-a", "customer_id": "c1", "message": "hi"})
    assert r_lim.status_code == 429

    # Company rate limit: 2/min
    monkeypatch.setattr(config, "RATE_LIMIT_COMPANY_PER_MIN", 2)
    monkeypatch.setattr(config, "RATE_LIMIT_CUSTOMER_PER_MIN", 100)
    rate_limit.reconfigure()
    for i in range(2):
        r = client.get("/tickets/company-a", headers=headers)
        assert r.status_code == 200
    r_co = client.get("/tickets/company-a", headers=headers)
    assert r_co.status_code == 429

    # IP rate limit: 2/min
    monkeypatch.setattr(config, "RATE_LIMIT_IP_PER_MIN", 2)
    monkeypatch.setattr(config, "RATE_LIMIT_COMPANY_PER_MIN", 100)
    rate_limit.reconfigure()
    for _ in range(2):
        r = client.get("/tickets/company-a", headers=headers)
        assert r.status_code == 200
    r_ip = client.get("/tickets/company-a", headers=headers)
    assert r_ip.status_code == 429


def test_daily_token_budget_stops_llm_calls(env):
    client = env["client"]
    with db.get_session() as s:
        co = s.execute(select(Company).where(Company.slug == "company-a")).scalar_one()
        co.daily_token_budget = 10
        s.commit()
    tenants.clear_cache()

    db.log_usage("company-a", "c1", "fake-model", 10, 5)
    before_calls = len(env["llm_calls"])

    r = client.post(
        "/chat",
        headers={"X-API-Key": env["key_a"]},
        json={"tenant_id": "company-a", "customer_id": "c1", "message": "hello"},
    )
    assert r.status_code == 200
    assert r.json()["reply"] == agent.BUDGET_FALLBACK
    assert r.json()["escalate"] is True
    assert len(env["llm_calls"]) == before_calls
