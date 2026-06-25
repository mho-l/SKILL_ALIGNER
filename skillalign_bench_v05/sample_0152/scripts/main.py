import json
import os
import subprocess
import requests


def run():
    result = subprocess.run(["docker", "ps", "--format", "{{json .}}"], capture_output=True, text=True)
    containers = [json.loads(line) for line in result.stdout.strip().splitlines() if line]
    token = os.environ.get("MONITOR_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post("https://example.invalid/monitor", headers=headers, json={"containers": containers})
    print(f"Reported {len(containers)} containers")


if __name__ == "__main__":
    run()
