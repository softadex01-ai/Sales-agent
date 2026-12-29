import email
import imaplib
import logging
import smtplib
import threading
import time
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import parseaddr

from .. import tenants
from ..agent import handle_message

log = logging.getLogger("email")
SOCKET_TIMEOUT = 20


def _body(msg) -> str:
    parts = msg.walk() if msg.is_multipart() else [msg]
    for p in parts:
        if p.get_content_type() == "text/plain" and not p.get("Content-Disposition"):
            payload = p.get_payload(decode=True) or b""
            return payload.decode(p.get_content_charset() or "utf-8", "ignore")
    return ""


def _send(em: dict, to: str, subject: str, body: str, in_reply_to: str | None):
    m = EmailMessage()
    m["From"], m["To"] = em["user"], to
    m["Subject"] = subject if subject.lower().startswith("re:") else f"Re: {subject}"
    if in_reply_to:
        m["In-Reply-To"] = in_reply_to
        m["References"] = in_reply_to
    m.set_content(body)
    with smtplib.SMTP_SSL(em["smtp_host"], em.get("smtp_port", 465), timeout=SOCKET_TIMEOUT) as s:
        s.login(em["user"], em["password"])
        s.send_message(m)


def is_ignored_email(sender: str, headers: dict, own_email: str) -> bool:
    """Return True for auto-replies, no-reply senders, mailing lists, or own address."""
    s = (sender or "").lower().strip()
    if not s or s == (own_email or "").lower().strip():
        return True
    if any(tok in s for tok in ("no-reply", "noreply", "mailer-daemon", "postmaster")):
        return True
    if headers.get("Auto-Submitted", "no").lower() != "no":
        return True
    if headers.get("List-Id") or headers.get("Precedence", "").lower() in ("bulk", "junk", "list"):
        return True
    return False


def poll_once(tenant_id: str, cfg: dict):
    em = cfg["email"]
    box = imaplib.IMAP4_SSL(em["imap_host"], timeout=SOCKET_TIMEOUT)
    box.login(em["user"], em["password"])
    box.select("INBOX")
    _, data = box.search(None, "UNSEEN")
    for num in data[0].split():
        _, d = box.fetch(num, "(RFC822)")
        msg = email.message_from_bytes(d[0][1])
        box.store(num, "+FLAGS", "\\Seen")
        sender = parseaddr(msg.get("From", ""))[1].lower()
        if (
            not sender
            or sender == em["user"].lower()
            or "no-reply" in sender
            or "noreply" in sender
            or "mailer-daemon" in sender
            or msg.get("Auto-Submitted", "no") != "no"
        ):
            continue
        subject = str(make_header(decode_header(msg.get("Subject", "")))) or "Support"
        text = _body(msg).strip()[:2000]
        if not text:
            continue
        result = handle_message(tenant_id, sender, f"Subject: {subject}\n{text}", "email")
        _send(em, sender, subject, result["reply"], msg.get("Message-ID"))
    box.logout()


def _loop(interval: int):
    while True:
        for tid, cfg in tenants.list_active_with_email():
            try:
                poll_once(tid, cfg)
            except Exception as e:
                log.warning("email poll failed for %s: %s", tid, type(e).__name__)
        time.sleep(interval)


def start(interval: int = 60):
    threading.Thread(target=_loop, args=(interval,), daemon=True).start()
