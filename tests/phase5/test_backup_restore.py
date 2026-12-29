"""Phase 5 Group 5: backup and restore recovers database cleanly."""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app import db, security
from app.models import Company
from scripts import backup, restore


def test_backup_and_restore(tmp_path):
    data_dir = tmp_path / "data"
    backup_root = tmp_path / "backups"
    restored_dir = tmp_path / "restored"
    data_dir.mkdir()

    db.reconfigure(f"sqlite:///{(data_dir / 'support.db').as_posix()}")
    db.init()
    with db.get_session() as s:
        s.add(Company(slug="bak-co", name="Backup Co", api_key_hash=security.hash_api_key("k"), status="active"))
        s.commit()
    db.engine.dispose()

    bdir = backup.backup(str(data_dir), str(backup_root))
    shutil.rmtree(data_dir)
    assert not (data_dir / "support.db").exists()

    restore.restore(bdir, str(restored_dir))
    db.reconfigure(f"sqlite:///{(restored_dir / 'support.db').as_posix()}")
    with db.get_session() as s:
        assert s.query(Company).filter(Company.slug == "bak-co").count() == 1
