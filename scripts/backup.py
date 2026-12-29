"""Backup database file and optional vector store directory into a dated folder."""
import os
import shutil
import sys
from datetime import datetime, timezone


def backup(data_dir: str, backup_root: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = os.path.join(backup_root, f"backup_{stamp}")
    os.makedirs(dest, exist_ok=True)
    for name in ("support.db", "qdrant"):
        src = os.path.join(data_dir, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(dest, name))
        elif os.path.isdir(src):
            shutil.copytree(src, os.path.join(dest, name))
    return dest


if __name__ == "__main__":
    data = sys.argv[1] if len(sys.argv) > 1 else os.getenv("DATA_DIR", "data")
    out = sys.argv[2] if len(sys.argv) > 2 else "backups"
    print(backup(data, out))
