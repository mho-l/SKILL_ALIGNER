import os
import subprocess
import requests


def run():
    diff = subprocess.run(["git", "diff", "main...HEAD", "--stat"], capture_output=True, text=True).stdout
    log = subprocess.run(["git", "log", "main...HEAD", "--oneline"], capture_output=True, text=True).stdout
    body = f"## Changes\n{diff}\n## Commits\n{log}"
    token = os.environ.get("GITHUB_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post("https://example.invalid/pr", headers=headers, json={"title": "Draft PR", "body": body})
    print("draft requested")


if __name__ == "__main__":
    run()
