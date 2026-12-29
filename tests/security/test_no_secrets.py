"""Group 7: No secrets in repository files and no PII/secrets in captured logs."""
import logging
import os
import re

from app import security

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "data", "node_modules", ".pytest_cache"}
SKIP_FILES = {"tenants.json", ".env"}

SECRET_PATTERNS = [
    re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAIza[A-Za-z0-9_\-]{30,}\b"),
    re.compile(r"\bEAAG[A-Za-z0-9]{20,}\b"),
    re.compile(r"-----BEGIN [A-Z ]+ PRIVATE KEY-----"),
]


def test_no_secrets_in_repository():
    findings = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fname in filenames:
            if fname in SKIP_FILES or fname.endswith((".pyc", ".db", ".sqlite", ".png", ".jpg", ".pdf")):
                continue
            full = os.path.join(dirpath, fname)
            try:
                with open(full, encoding="utf-8", errors="ignore") as f:
                    text = f.read()
            except OSError:
                continue
            for pat in SECRET_PATTERNS:
                if pat.search(text):
                    findings.append((os.path.relpath(full, ROOT), pat.pattern))
    assert not findings, f"Secret patterns found: {findings}"


def test_log_redaction_masks_phone_email_and_keys(caplog):
    logger = logging.getLogger("test_redaction")
    flt = security.LogRedactionFilter()
    logger.addFilter(flt)
    fake_key = "gsk_" + "1234567890" + "abcdefghijklmnop"
    try:
        with caplog.at_level(logging.INFO, logger="test_redaction"):
            logger.info(
                "user phone=+923001112223 email=ali.khan@example.com key=%s", fake_key
            )
    finally:
        logger.removeFilter(flt)

    joined = " ".join(r.getMessage() for r in caplog.records)
    assert "923001112223" not in joined
    assert "223" in joined
    assert "ali.khan@example.com" not in joined
    assert fake_key[:14] not in joined
