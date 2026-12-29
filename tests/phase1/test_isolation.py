"""Phase 1 Group 3: strict cross-company isolation for authenticated users."""
from app import db


def test_company_a_user_cannot_touch_company_b(p1):
    client = p1["client"]
    tok_a = p1["login_as"]("admin@alpha.com")["access_token"]
    h_a = {"Authorization": f"Bearer {tok_a}"}

    db.create_ticket("beta", "cust-b", "api", "BETA_SECRET_ISSUE", "neutral")

    # Cannot update or disable company B's user
    r_team = client.patch(f"/team/{p1['ids']['admin_b']}", headers=h_a, json={"status": "disabled"})
    assert r_team.status_code == 404

    # Cannot read company B's tickets via slug
    r_tix = client.get("/tickets/beta", headers=h_a)
    assert r_tix.status_code == 404
    assert "BETA_SECRET_ISSUE" not in r_tix.text

    # Passing company_id of B in body is rejected by extra="forbid"
    r_extra = client.patch(
        "/settings",
        headers=h_a,
        json={"name": "Hijack", "company_id": p1["ids"]["comp_b"]},
    )
    assert r_extra.status_code == 422

    # Team listing only returns Alpha users
    team = client.get("/team", headers=h_a).json()
    emails = {u["email"] for u in team}
    assert "admin@alpha.com" in emails
    assert "admin@beta.com" not in emails
