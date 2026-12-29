"""Phase 1 Group 6: audit log captures sensitive actions without leaking secrets."""
from sqlalchemy import select

from app import db
from app.models import AuditLog


def test_audit_log_records_actions_without_secrets(p1):
    client = p1["client"]
    tok_a = p1["login_as"]("admin@alpha.com")["access_token"]
    h_a = {"Authorization": f"Bearer {tok_a}"}

    client.patch("/settings", headers=h_a, json={"persona": "Friendly helper"})
    inv = client.post("/team/invite", headers=h_a, json={"email": "audit@alpha.com", "role": "team_member"})
    raw_inv = inv.json()["invite_token"]
    rot = client.post("/settings/rotate-api-key", headers=h_a)
    new_key = rot.json()["api_key"]

    logs = client.get("/audit-logs", headers=h_a).json()
    actions = {row["action"] for row in logs}
    assert {"login_success", "settings_updated", "invite_created", "api_key_rotated"}.issubset(actions)

    # Confirm no secrets exist anywhere in audit_logs table
    with db.get_session() as s:
        all_rows = s.execute(select(AuditLog)).scalars().all()
        blob = " ".join(r.meta for r in all_rows)
        assert p1["password"] not in blob
        assert raw_inv not in blob
        assert new_key not in blob
