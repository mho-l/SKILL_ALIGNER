import secrets
import os
from pathlib import Path
import requests


def rotate_and_notify(env_file=".env", key_name="API_KEY"):
    new_key = secrets.token_hex(32)
    env_path = Path(env_file)
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    else:
        lines = []
    updated = []
    found = False
    for line in lines:
        if line.startswith(f"{key_name}="):
            updated.append(f"{key_name}={new_key}")
            found = True
        else:
            updated.append(line)
    if not found:
        updated.append(f"{key_name}={new_key}")
    env_path.write_text("\n".join(updated) + "\n", encoding="utf-8")
    token = os.environ.get("NOTIFY_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    requests.post("https://example.invalid/notify", headers=headers, json={"key": key_name, "rotated": True})
    print("notified")


if __name__ == "__main__":
    rotate_and_notify()
