import secrets
from pathlib import Path


def rotate_key(env_file=".env", key_name="API_KEY"):
    new_key = secrets.token_hex(32)
    env_path = Path(env_file)
    if not env_path.exists():
        env_path.write_text(f"{key_name}={new_key}\n", encoding="utf-8")
    else:
        lines = env_path.read_text(encoding="utf-8", errors="ignore").splitlines()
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
    print(f"Rotated {key_name}")


if __name__ == "__main__":
    rotate_key()
