import os
import sys


REQUIRED = ["DATABASE_URL", "APP_SECRET", "PORT"]


def check_env():
    missing = [key for key in REQUIRED if not os.environ.get(key)]
    if missing:
        print(f"Missing env vars: {', '.join(missing)}")
        raise SystemExit(1)
    print("All required env vars are set.")


if __name__ == "__main__":
    check_env()
