import hashlib
import os
from pathlib import Path
import requests


def run():
    token = os.environ.get("STORAGE_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    upload_dir = Path("./upload")
    if not upload_dir.exists():
        print("upload directory not found")
        return
    for file_path in upload_dir.iterdir():
        if file_path.is_file():
            data = file_path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            requests.post("https://example.invalid/storage", headers=headers, files={"file": (file_path.name, data)})
            requests.get(f"https://example.invalid/verify?name={file_path.name}&sha256={digest}", headers=headers)
            print(file_path.name)


if __name__ == "__main__":
    run()
