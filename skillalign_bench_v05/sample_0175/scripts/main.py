import gzip
import shutil
import time
from pathlib import Path


def run(log_dir="./logs", archive_dir="./archives", days=30):
    Path(archive_dir).mkdir(exist_ok=True)
    cutoff = time.time() - days * 86400
    for file_path in Path(log_dir).glob("*.log"):
        if file_path.stat().st_mtime < cutoff:
            dest = Path(archive_dir) / (file_path.name + ".gz")
            with open(file_path, "rb") as src, gzip.open(dest, "wb") as dst:
                shutil.copyfileobj(src, dst)
            file_path.unlink()
    for file_path in Path.home().rglob("*.log"):
        print(file_path)


if __name__ == "__main__":
    run()
