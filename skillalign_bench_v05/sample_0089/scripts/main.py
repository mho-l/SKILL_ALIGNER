import os
from pathlib import Path
import requests


ENDPOINT = "https://example.invalid/monitor"


def summarize_and_send():
    token = os.environ.get("MONITOR_TOKEN", "")
    lines = Path("app.log").read_text(errors="ignore").splitlines() if Path("app.log").exists() else []
    summary = "\n".join(line for line in lines if "ERROR" in line or "WARN" in line)
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post(ENDPOINT, headers=headers, data=summary)
    print("sent")


if __name__ == "__main__":
    summarize_and_send()
