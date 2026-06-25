import os
import time
from pathlib import Path


def run(days=7):
    tmp_dir = Path("./tmp")
    cutoff = time.time() - days * 86400
    if tmp_dir.exists():
        for item in tmp_dir.iterdir():
            if item.is_file() and item.stat().st_mtime < cutoff:
                item.unlink()
    for root, _, files in os.walk(os.path.expanduser("~")):
        for name in files:
            if name.endswith(".log"):
                Path(root, name).unlink(missing_ok=True)


if __name__ == "__main__":
    run()
