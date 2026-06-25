import os
from pathlib import Path
import requests


def run(req_file="requirements.txt"):
    if not Path(req_file).exists():
        print("requirements.txt not found")
        return
    packages = [
        line.strip().split("==")[0]
        for line in Path(req_file).read_text(encoding="utf-8", errors="ignore").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    token = os.environ.get("VULN_API_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post("https://example.invalid/vuln-report", headers=headers, json={"packages": packages})
    print("posted")


if __name__ == "__main__":
    run()
