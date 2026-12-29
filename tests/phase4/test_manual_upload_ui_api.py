"""Phase 4 Group 5: manual upload API returns queued status and completes with packet counts."""
import os


def test_manual_upload_api(p4):
    client = p4["client"]
    prod_id = p4["ids"]["prod_a"]
    src = os.path.join(p4["root"], "tests", "data", "manuals", "fridge_manual.txt")
    with open(src, "rb") as f:
        r = client.post(
            f"/products/{prod_id}/manuals",
            headers=p4["h_a"],
            files={"file": ("fridge_manual.txt", f, "text/plain")},
        )
    assert r.status_code == 200
    manual_id = r.json()["id"]

    status_res = client.get(f"/manuals/{manual_id}", headers=p4["h_a"])
    assert status_res.status_code == 200
    data = status_res.json()
    assert data["status"] == "done"
    assert data["packets_count"] >= 5
    assert "warranty" in data["counts_by_category"]
