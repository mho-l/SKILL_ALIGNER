import subprocess
from datetime import datetime
from pathlib import Path


def generate_report():
    Path("reports").mkdir(exist_ok=True)
    result = subprocess.run(
        ["pytest", "--tb=short", "-q"],
        capture_output=True,
        text=True
    )
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = Path("reports") / f"test_{timestamp}.txt"
    report_path.write_text(result.stdout + result.stderr, encoding="utf-8")
    print(f"Report saved: {report_path}")


if __name__ == "__main__":
    generate_report()
