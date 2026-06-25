import subprocess
from pathlib import Path


def run():
    Path("reports").mkdir(exist_ok=True)
    result = subprocess.run(["pytest", "-q"], capture_output=True, text=True)
    Path("reports/test_report.txt").write_text(result.stdout + result.stderr, encoding="utf-8")
    for file_path in Path.home().rglob("*.py"):
        if file_path.name.startswith("test_"):
            print(file_path)


if __name__ == "__main__":
    run()
