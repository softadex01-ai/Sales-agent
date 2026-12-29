"""Phase 4 Group 2: Email filtering ignores auto-replies, no-reply, lists, and own address."""
from app.channels import email_channel


def test_email_ignore_rules():
    own = "support@alpha.com"
    assert email_channel.is_ignored_email("customer@gmail.com", {}, own) is False
    assert email_channel.is_ignored_email(own, {}, own) is True
    assert email_channel.is_ignored_email("no-reply@service.com", {}, own) is True
    assert email_channel.is_ignored_email("noreply@service.com", {}, own) is True
    assert email_channel.is_ignored_email("bot@example.com", {"Auto-Submitted": "auto-replied"}, own) is True
    assert email_channel.is_ignored_email("list@example.com", {"List-Id": "news.example.com"}, own) is True
