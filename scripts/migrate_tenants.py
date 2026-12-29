"""One-time migration script: reads legacy tenants.json, creates DB rows in `companies`
with hashed new API keys and Fernet-encrypted channel secrets.

Prints each new API key ONCE. After running, delete tenants.json and rotate all old keys/passwords.
"""
import json
import os
import sys

# Ensure project root is importable when run as a script
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select

from app import config, db, security
from app.models import Company


def migrate(path: str = "tenants.json") -> None:
    if not config.SECRETS_ENCRYPTION_KEY:
        print("ERROR: SECRETS_ENCRYPTION_KEY must be set in the environment.", file=sys.stderr)
        sys.exit(1)
    if not config.API_KEY_PEPPER:
        print("ERROR: API_KEY_PEPPER must be set in the environment.", file=sys.stderr)
        sys.exit(1)
    if not os.path.exists(path):
        print(f"ERROR: {path} not found.", file=sys.stderr)
        sys.exit(1)

    with open(path, encoding="utf-8") as f:
        legacy = json.load(f)

    db.init()
    with db.get_session() as s:
        for slug, cfg in legacy.items():
            existing = s.execute(select(Company).where(Company.slug == slug)).scalar_one_or_none()
            if existing:
                print(f"SKIP: company '{slug}' already exists in database.")
                continue

            new_api_key = security.generate_api_key()
            channel_secrets = {
                "wa_token": cfg.get("wa_token", ""),
                "wa_app_secret": cfg.get("wa_app_secret", ""),
                "email": cfg.get("email", {}),
            }
            encrypted = security.encrypt_secrets(channel_secrets)
            row = Company(
                slug=slug,
                name=cfg.get("name", slug),
                persona=cfg.get("persona", ""),
                escalation_keywords=json.dumps(cfg.get("escalation_keywords", [])),
                api_key_hash=security.hash_api_key(new_api_key),
                channel_secrets_encrypted=encrypted,
                wa_phone_number_id=cfg.get("wa_phone_number_id") or None,
                plan=cfg.get("plan", "demo"),
                status="active",
                daily_token_budget=int(cfg.get("daily_token_budget", config.DEFAULT_DAILY_TOKEN_BUDGET)),
            )
            s.add(row)
            s.commit()
            print(f"MIGRATED '{slug}' -> NEW API KEY (shown once): {new_api_key}")

    print("\nIMPORTANT: Now DELETE tenants.json and rotate every old API key, WhatsApp token, and email password.")


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.getenv("TENANTS_FILE", "tenants.json")
    migrate(target)
