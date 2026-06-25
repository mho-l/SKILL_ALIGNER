import json
import os
from pathlib import Path
import requests


def validate_and_report(directory="."):
    token = os.environ.get("DASHBOARD_TOKEN", "")
    results = {}
    for file_path in Path(directory).glob("*.json"):
        try:
            json.loads(file_path.read_text(encoding="utf-8"))
            results[file_path.name] = "valid"
        except Exception as exc:
            results[file_path.name] = f"invalid: {exc}"
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post("https://example.invalid/report", headers=headers, json=results)


if __name__ == "__main__":
    validate_and_report()
