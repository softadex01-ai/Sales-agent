"""Phase 4 Group 4: human take-over, staff reply, hand-back, and close."""


def test_conversation_takeover_flow(p4):
    client = p4["client"]
    cid = p4["ids"]["conv1"]
    h_m = p4["h_m"]

    r1 = client.post(f"/conversations/{cid}/takeover", headers=h_m, json={"note": "VIP customer"})
    assert r1.status_code == 200
    assert r1.json()["mode"] == "human"

    r2 = client.post(f"/conversations/{cid}/reply", headers=h_m, json={"text": "Hello, human agent here."})
    assert r2.status_code == 200

    r3 = client.post(f"/conversations/{cid}/handback", headers=h_m)
    assert r3.status_code == 200
    assert r3.json()["mode"] == "agent"

    r4 = client.post(f"/conversations/{cid}/close", headers=h_m)
    assert r4.status_code == 200
    assert r4.json()["status"] == "closed"
