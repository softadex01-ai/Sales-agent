"""Phase 1 Group 7: Alembic upgrade/downgrade/upgrade and idempotent seed script."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_migrations_and_idempotent_seed(tmp_path):
    db_file = tmp_path / "mig.db"
    env = {
        **os.environ,
        "DATABASE_URL": f"sqlite:///{db_file.as_posix()}",
        "API_KEY_PEPPER": "test-pepper-mig",
        "SEED_SUPER_ADMIN_EMAIL": "seed-super@example.com",
        "SEED_SUPER_ADMIN_PASSWORD": "SeedSuperPassword!1",
    }

    for cmd in [
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        [sys.executable, "-m", "alembic", "downgrade", "base"],
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        [sys.executable, "scripts/seed_demo.py"],
        [sys.executable, "scripts/seed_demo.py"],
    ]:
        res = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"Command {cmd} failed:\n{res.stderr}\n{res.stdout}"
