"""Phase 3 Group 1: full ticket creation journey creates one ticket with event & notification."""
from app import agent_tools, db
from app.models import Notification, Ticket, TicketEvent


def test_full_ticket_journey(p3):
    cid = p3["ids"]["comp_a"]
    cust_id = p3["ids"]["cust_a"]

    res_save = agent_tools.execute_tool(
        cid,
        cust_id,
        "save_customer_details",
        {
            "name": "Ali Khan",
            "phone": "03001234567",
            "email": "ali@example.com",
            "address": "House 12, Street 5, Model Town",
            "city": "Lahore",
        },
    )
    assert res_save["ok"] is True

    res_ticket = agent_tools.execute_tool(
        cid,
        cust_id,
        "create_ticket",
        {
            "type": "warranty_claim",
            "problem": "Fridge not cooling after trying thermostat reset",
            "steps_tried": ["checked plug", "set to 4C"],
            "confirmed": True,
        },
    )
    assert res_ticket["ok"] is True
    assert res_ticket["ticket_number"].startswith("DAW-")

    with db.get_session() as s:
        assert s.query(Ticket).count() == 1
        assert s.query(TicketEvent).filter(TicketEvent.ticket_id == res_ticket["ticket_id"]).count() == 1
        assert s.query(Notification).filter(Notification.company_id == cid).count() == 1
