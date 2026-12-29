"""Phase 3 Group 2: create_ticket refuses without explicit confirmation."""
from app import agent_tools, db
from app.models import Ticket


def test_confirmation_required(p3):
    cid = p3["ids"]["comp_a"]
    cust_id = p3["ids"]["cust_a"]

    agent_tools.execute_tool(
        cid,
        cust_id,
        "save_customer_details",
        {"name": "Sara Ahmed", "phone": "03211234567", "address": "Flat 4, Gulberg", "city": "Lahore"},
    )
    res = agent_tools.execute_tool(
        cid,
        cust_id,
        "create_ticket",
        {"type": "warranty_claim", "problem": "Not cooling at all", "confirmed": False},
    )
    assert res["ok"] is False
    assert "confirmation" in res["error"].lower()
    with db.get_session() as s:
        assert s.query(Ticket).count() == 0
