"""Phase 1 Group 4: suspended company blocks logins, active JWTs, and API keys."""


def test_suspension_and_reactivation(p1):
    client = p1["client"]
    tok_super = p1["login_as"]("super@test.com")["access_token"]
    h_super = {"Authorization": f"Bearer {tok_super}"}
    tok_a = p1["login_as"]("admin@alpha.com")["access_token"]
    comp_a = p1["ids"]["comp_a"]

    # Suspend Alpha
    assert client.post(f"/admin/companies/{comp_a}/suspend", headers=h_super).status_code == 200

    # Login refused
    r_login = client.post("/auth/login", json={"email": "admin@alpha.com", "password": p1["password"]})
    assert r_login.status_code == 403

    # Existing JWT refused
    r_me = client.get("/me", headers={"Authorization": f"Bearer {tok_a}"})
    assert r_me.status_code == 403

    # API key refused
    r_api = client.get("/tickets/alpha", headers={"X-API-Key": p1["key_a"]})
    assert r_api.status_code == 403

    # Reactivate restores access
    assert client.post(f"/admin/companies/{comp_a}/activate", headers=h_super).status_code == 200
    assert client.get("/me", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 200
    assert client.get("/tickets/alpha", headers={"X-API-Key": p1["key_a"]}).status_code == 200
