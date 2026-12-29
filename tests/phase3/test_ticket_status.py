"""Phase 3 Group 6: ticket status transition rules and event history."""
from app import agent_tools


def test_ticket_status_transitions(p3):
    client = p3["client"]
    h_a = p3["h_a"]
    cid = p3["ids"]["comp_a"]
    cust_id = p3["ids"]["cust_a"]

    agent_tools.execute_tool(
        cid,
        cust_id,
        "save_customer_details",
        {"name": "Zain", "phone": "03001112233", "address": "House 9, DHA", "city": "Karachi"},
    )
    created = agent_tools.execute_tool(
        cid,
        cust_id,
        "create_ticket",
        {"type": "paid_service", "problem": "Need maintenance visit", "confirmed": True},
    )
    tid = created["ticket_id"]

    assert client.patch(f"/tickets/{tid}/status", headers=h_a, json={"status": "assigned"}).status_code == 200
    assert client.patch(f"/tickets/{tid}/status", headers=h_a, json={"status": "technician_scheduled"}).status_code == 200
    assert client.patch(f"/tickets/{tid}/status", headers=h_a, json={"status": "resolved"}).status_code == 200
    assert client.patch(f"/tickets/{tid}/status", headers=h_a, json={"status": "closed"}).status_code == 200

    # Forbidden transition: closed -> open
    assert client.patch(f"/tickets/{tid}/status", headers=h_a, json={"status": "open"}).status_code == 400

    detail = client.get(f"/tickets/{tid}", headers=h_a).json()
    assert len(detail["events"]) == 5  # created + 4 status changes
