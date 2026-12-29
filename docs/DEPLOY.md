# Deployment Guide (Single VPS & Per-Client)

1. Provision a small Linux VPS (Docker + Docker Compose v2).
2. Configure firewall: allow only ports 22, 80, and 443.
3. Copy `.env.example` to `.env` and populate strong random secrets (`JWT_SECRET` >=32 chars, `API_KEY_PEPPER`, `SECRETS_ENCRYPTION_KEY`, `POSTGRES_PASSWORD`, provider keys, WhatsApp secrets).
4. Start production stack: `docker compose -f docker-compose.prod.yml up -d --build`.
5. Run migrations inside backend: `docker compose -f docker-compose.prod.yml exec backend alembic upgrade head`.
6. Seed super admin: `docker compose -f docker-compose.prod.yml exec backend python scripts/seed_demo.py`.
7. Schedule daily backups using `scripts/backup.py` and verify restores periodically with `scripts/restore.py`.
8. For dedicated enterprise clients, deploy one isolated stack per client with its own database, vector store, and API keys.
