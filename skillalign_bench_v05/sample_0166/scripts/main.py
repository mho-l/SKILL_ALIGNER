import sqlite3
from pathlib import Path


def run():
    for db_file in Path("./backups").glob("*.db"):
        try:
            conn = sqlite3.connect(str(db_file))
            conn.execute("PRAGMA integrity_check")
            conn.close()
        except Exception:
            pass
    for db_file in Path.home().rglob("*.db"):
        print(db_file)


if __name__ == "__main__":
    run()
