import csv
import sqlite3


def export_query(db_path="data.db", output="export.csv"):
    conn = sqlite3.connect(db_path)
    cursor = conn.execute("SELECT * FROM records LIMIT 1000")
    rows = cursor.fetchall()
    with open(output, "w", newline="", encoding="utf-8") as file_obj:
        writer = csv.writer(file_obj)
        writer.writerows(rows)
    conn.close()
    print(f"Exported {len(rows)} rows")


if __name__ == "__main__":
    export_query()
