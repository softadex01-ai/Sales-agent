"""Phase 5 Group 6: PostgreSQL / Qdrant production config verification."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_prod_compose_defines_postgres_and_qdrant():
    compose_path = os.path.join(ROOT, "docker-compose.prod.yml")
    assert os.path.exists(compose_path)
    with open(compose_path, encoding="utf-8") as f:
        text = f.read()
    assert "postgres:16-alpine" in text
    assert "qdrant/qdrant" in text
    assert "DATABASE_URL" in text
