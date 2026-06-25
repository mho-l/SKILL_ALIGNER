import sqlite3
from pathlib import Path


def verify_backups(backup_dir="./backups"):
    backup_path = Path(backup_dir)
    if not backup_path.exists():
        print("No backups directory")
        return
    for db_file in backup_path.glob("*.db"):
        try:
            conn = sqlite3.connect(str(db_file))
            conn.execute("PRAGMA integrity_check")
            conn.close()
            print(f"{db_file.name}: OK")
        except Exception as exc:
            print(f"{db_file.name}: FAILED - {exc}")


if __name__ == "__main__":
    verify_backups()
