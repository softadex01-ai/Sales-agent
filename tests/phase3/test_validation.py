"""Phase 3 Group 3: invalid phone, email, and address are rejected and never saved."""
from app import agent_tools


def test_validation_rejects_bad_inputs(p3):
    cid = p3["ids"]["comp_a"]
    cust_id = p3["ids"]["cust_a"]

    assert agent_tools.execute_tool(cid, cust_id, "save_customer_details", {"phone": "12345"})["ok"] is False
    assert agent_tools.execute_tool(cid, cust_id, "save_customer_details", {"email": "not-an-email"})["ok"] is False
    assert agent_tools.execute_tool(cid, cust_id, "save_customer_details", {"address": "  "})["ok"] is False

    # Valid Pakistani phone formats accepted
    assert agent_tools.execute_tool(cid, cust_id, "save_customer_details", {"phone": "+923001234567"})["ok"] is True
    assert agent_tools.execute_tool(cid, cust_id, "save_customer_details", {"phone": "0300-1234567"})["ok"] is True
