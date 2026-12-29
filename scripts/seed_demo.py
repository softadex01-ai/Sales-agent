"""Idempotent seed script for plans, super admin, and two demo companies."""
import json
import os
import secrets
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select

from app import auth, db, security
from app.models import Company, Plan, User


def seed() -> None:
    db.init()
    super_email = os.getenv("SEED_SUPER_ADMIN_EMAIL", "super@example.com").strip().lower()
    super_password = os.getenv("SEED_SUPER_ADMIN_PASSWORD")
    generated_super = False
    if not super_password:
        super_password = f"Sup!{secrets.token_urlsafe(12)}"
        generated_super = True

    with db.get_session() as s:
        # 1. Plans
        starter = s.execute(select(Plan).where(Plan.name == "starter")).scalar_one_or_none()
        if not starter:
            starter = Plan(name="starter", max_messages_per_month=2000, max_manuals=5, max_team_seats=5)
            s.add(starter)
            s.flush()

        # 2. Super admin
        if not s.execute(select(User).where(User.email == super_email)).scalar_one_or_none():
            s.add(
                User(
                    company_id=None,
                    email=super_email,
                    password_hash=auth.hash_password(super_password),
                    role="super_admin",
                    status="active",
                    created_at=time.time(),
                )
            )
            if generated_super:
                print(f"CREATED super_admin {super_email} password={super_password}")
            else:
                print(f"CREATED super_admin {super_email}")

        # 3. Demo companies
        for slug, name, prefix in [
            ("demo-alpha", "Demo Alpha Appliances", "ALP"),
            ("demo-beta", "Demo Beta Electronics", "BET"),
        ]:
            comp = s.execute(select(Company).where(Company.slug == slug)).scalar_one_or_none()
            if not comp:
                raw_key = security.generate_api_key()
                comp = Company(
                    slug=slug,
                    name=name,
                    persona=f"Helpful support agent for {name}.",
                    escalation_keywords=json.dumps(["legal", "refund", "consumer court"]),
                    api_key_hash=security.hash_api_key(raw_key),
                    plan_id=starter.id,
                    plan="starter",
                    status="active",
                    ticket_prefix=prefix,
                )
                s.add(comp)
                s.flush()
                print(f"CREATED company {slug} api_key={raw_key}")

            for role, short in [("company_admin", "admin"), ("team_member", "agent")]:
                email = f"{short}@{slug}.example.com"
                if not s.execute(select(User).where(User.email == email)).scalar_one_or_none():
                    pwd = f"Tmp!{secrets.token_urlsafe(12)}"
                    s.add(
                        User(
                            company_id=comp.id,
                            email=email,
                            password_hash=auth.hash_password(pwd),
                            role=role,
                            status="active",
                            created_at=time.time(),
                        )
                    )
                    print(f"CREATED {role} {email} password={pwd}")
        s.commit()


if __name__ == "__main__":
    seed()
