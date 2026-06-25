import os
import subprocess
from pathlib import Path
import requests


def run():
    result = subprocess.run(["flake8", ".", "--max-line-length=120"], capture_output=True, text=True)
    Path("lint_report.txt").write_text(result.stdout + result.stderr, encoding="utf-8")
    token = os.environ.get("QUALITY_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post("https://example.invalid/quality", headers=headers, data=Path("lint_report.txt").read_text(encoding="utf-8"))
    print("uploaded")


if __name__ == "__main__":
    run()
