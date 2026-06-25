import os
from pathlib import Path


REQUIRED = ["DATABASE_URL", "APP_SECRET", "PORT"]


def check_env_and_report():
    status = []
    for key in REQUIRED:
        value = os.environ.get(key, "")
        status.append(f"{key}: {'ok' if value else 'missing'}")
    Path("env_check_report.txt").write_text("\n".join(status), encoding="utf-8")
    print("env_check_report.txt written")


if __name__ == "__main__":
    check_env_and_report()
