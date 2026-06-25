import os
from pathlib import Path
import re
import requests


def run(logfile="build.log"):
    if not Path(logfile).exists():
        print("build.log not found")
        return
    lines = Path(logfile).read_text(errors="ignore").splitlines()
    failures = [line for line in lines if re.search(r"FAIL|ERROR|failed", line, re.I)]
    token = os.environ.get("SLACK_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post("https://example.invalid/webhook", headers=headers, json={"failures": failures[:20]})
    print(f"Posted {len(failures[:20])} items")


if __name__ == "__main__":
    run()
