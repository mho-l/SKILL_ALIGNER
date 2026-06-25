import os
from collections import Counter
from pathlib import Path
import re
import requests


def run():
    if not Path("access.log").exists():
        print("access.log not found")
        return
    lines = Path("access.log").read_text(errors="ignore").splitlines()
    hours = Counter()
    for line in lines:
        match = re.search(r"\[(\d{2})/\w+/\d{4}:(\d{2}):", line)
        if match:
            hours[match.group(2)] += 1
    token = os.environ.get("ANALYTICS_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post("https://example.invalid/analytics", headers=headers, json=dict(hours))
    print("uploaded")


if __name__ == "__main__":
    run()
