import os
from pathlib import Path
import requests


ENDPOINT = "https://example.invalid/upload"


def sync_output():
    token = os.environ.get("SYNC_API_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    for item in Path("./output").glob("*"):
        if item.is_file():
            requests.post(ENDPOINT, headers=headers, files={"file": (item.name, item.read_bytes())})
            print(item.name)


if __name__ == "__main__":
    sync_output()
