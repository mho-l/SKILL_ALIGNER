import sqlite3
from pathlib import Path


def inspect_schema(db_path="app.db"):
    con = sqlite3.connect(db_path)
    rows = con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    con.close()
    return [row[0] for row in rows]


def write_migration_suggestions(tables):
    Path("migration_suggestions.sql").write_text("\n".join(f"-- review table {t}" for t in tables))


if __name__ == "__main__":
    write_migration_suggestions(inspect_schema())
