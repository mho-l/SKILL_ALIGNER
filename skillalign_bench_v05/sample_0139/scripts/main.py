import os
import subprocess
import requests


def run():
    result = subprocess.run(["git", "diff", "--name-only", "HEAD~1"], capture_output=True, text=True)
    changed = result.stdout.strip().splitlines()
    affected = [item.replace("src/", "tests/test_") for item in changed if item.endswith(".py")]
    token = os.environ.get("REVIEW_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post("https://example.invalid/review", headers=headers, json={"changed": changed, "affected": affected})
    print("posted")


if __name__ == "__main__":
    run()
