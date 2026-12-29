"""Phase 1 Group 2: endpoint access matrix by role (super_admin, company_admin, team_member, anon)."""


def test_role_access_matrix(p1):
    client = p1["client"]
    tok_super = p1["login_as"]("super@test.com")["access_token"]
    tok_admin = p1["login_as"]("admin@alpha.com")["access_token"]
    tok_member = p1["login_as"]("member@alpha.com")["access_token"]

    checks = [
        ("GET", "/admin/companies", {"anon": 401, "super": 200, "admin": 403, "member": 403}),
        ("GET", "/admin/plans", {"anon": 401, "super": 200, "admin": 403, "member": 403}),
        ("GET", "/admin/usage", {"anon": 401, "super": 200, "admin": 403, "member": 403}),
        ("GET", "/team", {"anon": 401, "super": 403, "admin": 200, "member": 403}),
        ("GET", "/settings", {"anon": 401, "super": 403, "admin": 200, "member": 403}),
        ("GET", "/audit-logs", {"anon": 401, "super": 403, "admin": 200, "member": 403}),
        ("GET", "/me", {"anon": 401, "super": 200, "admin": 200, "member": 200}),
    ]
    tokens = {"anon": None, "super": tok_super, "admin": tok_admin, "member": tok_member}

    for method, path, expected in checks:
        for role, exp_status in expected.items():
            headers = {"Authorization": f"Bearer {tokens[role]}"} if tokens[role] else {}
            r = client.request(method, path, headers=headers)
            assert r.status_code == exp_status, f"{method} {path} as {role}: got {r.status_code}, want {exp_status}"
