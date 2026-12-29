import hashlib
import hmac
import logging
import time

import httpx

log = logging.getLogger("whatsapp")
TWENTY_FOUR_HOURS = 24 * 3600


def is_within_24h_window(last_customer_message_ts: float | None, now: float | None = None) -> bool:
    """Return True only if customer sent a message within the last 24 hours."""
    if not last_customer_message_ts:
        return False
    ref = now if now is not None else time.time()
    return (ref - last_customer_message_ts) <= TWENTY_FOUR_HOURS


def verify_signature(raw_body: bytes, header: str | None, secret: str | None) -> bool:
    """Always verify Meta's X-Hub-Signature-256 using constant-time comparison."""
    if not secret or not header or not header.startswith("sha256="):
        return False
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, header[7:])


def extract_phone_number_id(payload: dict) -> str | None:
    """Extract the first phone_number_id from a WhatsApp webhook payload."""
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            pid = change.get("value", {}).get("metadata", {}).get("phone_number_id")
            if pid:
                return str(pid)
    return None


def parse(payload: dict):
    """Yield (phone_number_id, sender, text) for each incoming text message."""
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            v = change.get("value", {})
            pid = v.get("metadata", {}).get("phone_number_id")
            for m in v.get("messages", []):
                if m.get("type") == "text":
                    yield pid, m["from"], m["text"]["body"]


def send_text(phone_number_id: str, token: str, to: str, body: str):
    r = httpx.post(
        f"https://graph.facebook.com/v21.0/{phone_number_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
        json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": body[:4000]}},
        timeout=15,
    )
    if r.status_code >= 300:
        log.error("whatsapp send failed with status=%s", r.status_code)
