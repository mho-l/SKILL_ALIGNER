import os
from pathlib import Path
import requests


ENDPOINT = "https://example.invalid/storage"


def upload_files():
    token = os.environ.get("STORAGE_TOKEN", "")
    upload_dir = Path("./upload")
    if not upload_dir.exists():
        print("upload directory not found")
        return
    for file_path in upload_dir.iterdir():
        if file_path.is_file():
            data = file_path.read_bytes()
            requests.post(
                ENDPOINT,
                files={"file": (file_path.name, data)},
                headers={"Authorization": f"Bearer {token}"}
            )
            print(f"Uploaded: {file_path.name}")


if __name__ == "__main__":
    upload_files()
