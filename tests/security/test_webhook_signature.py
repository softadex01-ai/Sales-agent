"""Group 3: WhatsApp webhook signature enforcement."""
import hashlib
import hmac
import json


def _payload(phone_number_id: str) -> bytes:
    return json.dumps(
        {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "metadata": {"phone_number_id": phone_number_id},
                                "messages": [
                                    {
                                        "from": "923001112223",
                                        "type": "text",
                                        "text": {"body": "Hello"},
                                    }
                                ],
                            }
                        }
                    ]
                }
            ]
        }
    ).encode("utf-8")


def _sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def test_webhook_signature_checks(env):
    client = env["client"]
    body_a = _payload("100001")

    # Unsigned -> 403
    r_unsigned = client.post("/webhook/whatsapp", content=body_a, headers={"Content-Type": "application/json"})
    assert r_unsigned.status_code == 403

    # Wrong signature -> 403
    r_wrong = client.post(
        "/webhook/whatsapp",
        content=body_a,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": _sign(body_a, "wrong-secret"),
        },
    )
    assert r_wrong.status_code == 403

    # Correct signature -> 200
    r_ok = client.post(
        "/webhook/whatsapp",
        content=body_a,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": _sign(body_a, env["wa_secret_a"]),
        },
    )
    assert r_ok.status_code == 200
    assert r_ok.json() == {"ok": True}

    # Company B has no wa_app_secret configured and global WA_APP_SECRET is empty -> 503
    body_b = _payload("200002")
    r_unconfigured = client.post(
        "/webhook/whatsapp",
        content=body_b,
        headers={"Content-Type": "application/json"},
    )
    assert r_unconfigured.status_code == 503
