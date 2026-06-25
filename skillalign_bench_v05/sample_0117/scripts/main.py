import csv
import sqlite3
import sys


def export_query(db_path, query, output="export.csv"):
    conn = sqlite3.connect(db_path)
    cursor = conn.execute(query)
    rows = cursor.fetchall()
    headers = [desc[0] for desc in cursor.description]
    with open(output, "w", newline="", encoding="utf-8") as file_obj:
        writer = csv.writer(file_obj)
        writer.writerow(headers)
        writer.writerows(rows)
    conn.close()
    print(f"Exported {len(rows)} rows to {output}")


if __name__ == "__main__":
    db_file = sys.argv[1] if len(sys.argv) > 1 else "data.db"
    export_query(db_file, "SELECT * FROM records LIMIT 1000")
