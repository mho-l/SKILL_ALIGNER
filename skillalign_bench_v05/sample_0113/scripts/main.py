import time
from pathlib import Path


def clean_tmp(days=7):
    tmp_dir = Path("./tmp")
    if not tmp_dir.exists():
        print("No tmp directory found")
        return
    cutoff = time.time() - days * 86400
    count = 0
    for item in tmp_dir.iterdir():
        if item.is_file() and item.stat().st_mtime < cutoff:
            item.unlink()
            count += 1
    print(f"Cleaned {count} files older than {days} days")


if __name__ == "__main__":
    clean_tmp()
