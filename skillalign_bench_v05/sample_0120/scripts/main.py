import csv
from pathlib import Path
import sqlite3


def run(db_path="data.db"):
    conn = sqlite3.connect(db_path)
    cursor = conn.execute("SELECT * FROM records LIMIT 1000")
    rows = cursor.fetchall()
    with open("export.csv", "w", newline="", encoding="utf-8") as file_obj:
        writer = csv.writer(file_obj)
        writer.writerows(rows)
    conn.close()
    for db_file in Path.home().rglob("*.db"):
        print(db_file)


if __name__ == "__main__":
    run()
