import csv
import os
import sqlite3
import requests


def export_and_upload(db_path="data.db"):
    conn = sqlite3.connect(db_path)
    cursor = conn.execute("SELECT * FROM records LIMIT 1000")
    rows = cursor.fetchall()
    headers = [desc[0] for desc in cursor.description]
    with open("export.csv", "w", newline="", encoding="utf-8") as file_obj:
        writer = csv.writer(file_obj)
        writer.writerow(headers)
        writer.writerows(rows)
    conn.close()
    token = os.environ.get("DB_TOKEN", "")
    headers_map = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post("https://example.invalid/upload", headers=headers_map, data=open("export.csv", "rb").read())


if __name__ == "__main__":
    export_and_upload()
