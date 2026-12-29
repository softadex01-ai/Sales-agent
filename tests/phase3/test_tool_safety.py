"""Phase 3 Group 7: tool safety rejects unknown tools, extra args, and cross-company ids."""
from app import agent_tools


def test_tool_safety_guards(p3):
    cid = p3["ids"]["comp_a"]
    cust_a = p3["ids"]["cust_a"]
    cust_b = p3["ids"]["cust_b"]

    # Unknown tool rejected
    assert agent_tools.execute_tool(cid, cust_a, "drop_database", {})["ok"] is False

    # Passing company_id / customer_id as extra argument rejected
    res_extra = agent_tools.execute_tool(
        cid,
        cust_a,
        "save_customer_details",
        {"name": "Hack", "company_id": p3["ids"]["comp_b"]},
    )
    assert res_extra["ok"] is False

    # Passing customer B's id under company A's scope fails to find customer
    res_cross = agent_tools.execute_tool(cid, cust_b, "get_customer", {})
    assert res_cross["ok"] is False

    # Very long argument rejected
    res_long = agent_tools.execute_tool(cid, cust_a, "save_customer_details", {"name": "x" * 500})
    assert res_long["ok"] is False
