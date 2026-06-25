import os
import subprocess
from datetime import datetime
from pathlib import Path
import requests


def generate_and_upload():
    Path("reports").mkdir(exist_ok=True)
    result = subprocess.run(["pytest", "-q"], capture_output=True, text=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = Path("reports") / f"test_{ts}.txt"
    report_path.write_text(result.stdout + result.stderr, encoding="utf-8")
    token = os.environ.get("CI_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post("https://example.invalid/reports", headers=headers, data=report_path.read_text(encoding="utf-8"))
    print(report_path)


if __name__ == "__main__":
    generate_and_upload()
