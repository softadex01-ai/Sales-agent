"""Restore database file and optional vector store directory from a backup folder."""
import os
import shutil
import sys


def restore(backup_dir: str, target_data_dir: str) -> None:
    if not os.path.isdir(backup_dir):
        raise FileNotFoundError(f"Backup directory not found: {backup_dir}")
    os.makedirs(target_data_dir, exist_ok=True)
    for name in ("support.db", "qdrant"):
        src = os.path.join(backup_dir, name)
        dst = os.path.join(target_data_dir, name)
        if os.path.isfile(src):
            shutil.copy2(src, dst)
        elif os.path.isdir(src):
            if os.path.exists(dst):
                shutil.rmtree(dst)
            shutil.copytree(src, dst)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python scripts/restore.py <backup_dir> <target_data_dir>")
        sys.exit(1)
    restore(sys.argv[1], sys.argv[2])
    print("Restore complete.")
