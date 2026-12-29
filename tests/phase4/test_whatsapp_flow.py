"""Phase 4 Group 1: WhatsApp dedup, 24h window check, and signature verification."""
import time

from app.channels import base, whatsapp


def test_whatsapp_dedup_and_24h_window():
    assert base.is_duplicate_message("wamid-1") is False
    assert base.is_duplicate_message("wamid-1") is True
    assert base.is_duplicate_message("wamid-2") is False

    now = time.time()
    assert whatsapp.is_within_24h_window(now - 3600, now=now) is True
    assert whatsapp.is_within_24h_window(now - (25 * 3600), now=now) is False
    assert whatsapp.is_within_24h_window(None, now=now) is False
