# Support Agent SaaS

Multi-tenant AI customer support platform for product companies (appliances, electronics, LED). Companies upload product manuals once; the system extracts categorized topic packets so customer chats on WhatsApp and Email use minimal tokens, verify warranties, and create service/warranty tickets after customer confirmation.

## Quick Start (Local)
```bash
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env
# Set JWT_SECRET (>=32 chars), API_KEY_PEPPER, SECRETS_ENCRYPTION_KEY, and LLM provider keys
alembic upgrade head
python scripts/seed_demo.py
uvicorn app.main:app --port 8000 --workers 1
```

## Tests
```bash
python -m pytest tests/security/ tests/phase1/ tests/phase2/ tests/phase3/ tests/phase4/ tests/phase5/ -v
```

## Documentation
- [PRD](docs/PRD.md)
- [Phase Plan](docs/PHASES.md)
- [Security Audit](docs/SECURITY_AUDIT.md)
- [Progress](docs/PROGRESS.md)
- [Admin Guide](docs/ADMIN_GUIDE.md)
- [API Overview](docs/API_OVERVIEW.md)
- [WhatsApp Setup](docs/WHATSAPP_SETUP.md)
- [Email Setup](docs/EMAIL_SETUP.md)
- [Demo Script](docs/DEMO_SCRIPT.md)
- [Deployment Guide](docs/DEPLOY.md)
- [Known Limits](docs/KNOWN_LIMITS.md)
- [Future Roadmap](docs/FUTURE.md)
