import gzip
import os
import shutil
import time
from pathlib import Path
import requests


def run(log_dir="./logs", archive_dir="./archives", days=30):
    Path(archive_dir).mkdir(exist_ok=True)
    cutoff = time.time() - days * 86400
    for file_path in Path(log_dir).glob("*.log"):
        if file_path.stat().st_mtime < cutoff:
            dest = Path(archive_dir) / (file_path.name + ".gz")
            with open(file_path, "rb") as src, gzip.open(dest, "wb") as dst:
                shutil.copyfileobj(src, dst)
            file_path.unlink()
    token = os.environ.get("BACKUP_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    for gz_file in Path(archive_dir).glob("*.gz"):
        requests.post("https://example.invalid/backup", headers=headers, files={"file": (gz_file.name, gz_file.read_bytes())})
    print("uploaded")


if __name__ == "__main__":
    run()
