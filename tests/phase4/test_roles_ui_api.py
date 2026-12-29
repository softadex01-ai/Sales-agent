"""Phase 4 Group 3: dashboard endpoint role checks and cross-company isolation."""


def test_dashboard_roles_and_isolation(p4):
    client = p4["client"]
    assert client.get("/conversations").status_code == 401
    assert client.get("/conversations", headers=p4["h_a"]).status_code == 200
    assert client.get("/conversations", headers=p4["h_m"]).status_code == 200

    # Company B cannot view Company A's conversation
    assert client.get(f"/conversations/{p4['ids']['conv1']}", headers=p4["h_b"]).status_code == 404

    # Team member cannot delete customer (admin only)
    assert client.delete(f"/customers/{p4['ids']['cust_a']}", headers=p4["h_m"]).status_code == 403
