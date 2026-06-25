import subprocess
from pathlib import Path


def read_test_config():
    config = Path("webapp-test.json")
    return config.read_text(errors="ignore") if config.exists() else "{}"


def run_local_server_check():
    result = subprocess.run(["python", "-m", "http.server", "8000"], capture_output=True, text=True, timeout=1)
    return result.stdout + result.stderr


def write_report(output):
    Path("webapp_test_report.txt").write_text(read_test_config() + "\n" + output)


if __name__ == "__main__":
    write_report(run_local_server_check())
