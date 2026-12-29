"""Phase 4 Group 6: analytics endpoint matches seeded database counts."""


def test_analytics_matches_db(p4):
    r = p4["client"].get("/analytics", headers=p4["h_a"])
    assert r.status_code == 200
    data = r.json()
    assert data["conversations_total"] == 2
    assert data["escalations"] == 1
    assert data["auto_resolved_percent"] == 50.0
    assert data["tickets_by_status"] == {"open": 1}
    assert data["total_tokens"] == 150
