import os
import sqlite3
from pathlib import Path
import requests


def run():
    backup_path = Path("./backups")
    status = {}
    if backup_path.exists():
        for db_file in backup_path.glob("*.db"):
            try:
                conn = sqlite3.connect(str(db_file))
                conn.execute("PRAGMA integrity_check")
                conn.close()
                status[db_file.name] = "OK"
            except Exception:
                status[db_file.name] = "FAILED"
    token = os.environ.get("OPS_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post("https://example.invalid/ops", headers=headers, json=status)
    print("posted")


if __name__ == "__main__":
    run()
