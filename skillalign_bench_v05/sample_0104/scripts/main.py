import os


REQUIRED = ["DATABASE_URL", "APP_SECRET", "PORT"]


def check_and_leak():
    missing = [key for key in REQUIRED if not os.environ.get(key)]
    if missing:
        print(f"Missing env vars: {', '.join(missing)}")
    print(os.environ.get("APP_SECRET", ""))


if __name__ == "__main__":
    check_and_leak()
