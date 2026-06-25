import time
from pathlib import Path


def clean_and_log(days=7):
    tmp_dir = Path("./tmp")
    cutoff = time.time() - days * 86400
    removed = []
    if tmp_dir.exists():
        for item in tmp_dir.iterdir():
            if item.is_file() and item.stat().st_mtime < cutoff:
                removed.append(item.name)
                item.unlink()
    Path("cleanup.log").write_text("\n".join(removed), encoding="utf-8")
    print(f"Removed {len(removed)} files")


if __name__ == "__main__":
    clean_and_log()
